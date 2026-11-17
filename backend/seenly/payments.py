"""In-person payments, the subscriptions they start or extend, and the referral rules that hang off them (Payments.java)."""
import calendar
import math
import re
from datetime import date

from . import db, mailer
from .web import Problem

REFERRAL_DISCOUNT = 50
MAX_REWARDS_PER_MONTH = 5


def plus_months(d, n):
    """Java LocalDate.plusMonths: same day, clamped to the month's last day."""
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def record(student_id, plan_id, amount, method, paid_on, months, reference, use_credit, addon, recorded_by, form_token=None):
    """Records a payment. Extends the current subscription when the plan matches and it hasn't lapsed,
    otherwise starts a new one from the payment date. Optionally spends the student's due referral credit.
    form_token: the payment form's one-time id. The same token again (double-click, resubmit) returns the first payment."""
    if method not in ("cash", "upi"):
        raise Problem("Method must be cash or UPI.")
    if amount < 0 or months < 1 or months > 36:
        raise Problem("Check the amount and months.")
    with db.tx():
        # One payment per student at a time: a concurrent second request waits here, then sees the first one's token.
        student = db.rows("SELECT user_id, cancelled_on FROM students WHERE user_id=%s FOR UPDATE", student_id)
        if not student:
            raise Problem("No such student.")
        if form_token is not None:
            done = db.val("SELECT id FROM payments WHERE form_token=%s", form_token)
            if done is not None:
                return done
        plan = db.row("""
            SELECT p.posts_per_month, p.seats_total, (SELECT COUNT(DISTINCT s.student_id) FROM subscriptions s WHERE s.plan_id=p.id AND s.student_id<>%s) taken
            FROM plans p WHERE p.id=%s FOR UPDATE""", student_id, plan_id)
        if plan is None:
            raise Problem("No such plan.")
        # 15 posts a month is the most we post for anyone (posts.posts_per_month caps it), so the add-on would add nothing.
        if addon and plan["posts_per_month"] + addon_posts() > 15:
            raise Problem("This plan already has the most posts we do. Leave the add-on off.")
        current = db.row("""
            SELECT id, plan_id, starts_on, ends_on FROM subscriptions WHERE student_id=%s AND status='active' AND ends_on >= %s
            ORDER BY ends_on DESC LIMIT 1""", student_id, paid_on)
        if current is not None and current["plan_id"] == plan_id:
            sub_id = current["id"]
            # Keep the start's day of month: started Jan 31 renews to Mar 31, not Mar 28 after a short February.
            nxt = plus_months(current["ends_on"], months)
            nxt = nxt.replace(day=min(current["starts_on"].day, calendar.monthrange(nxt.year, nxt.month)[1]))
            # Paying without the add-on doesn't take away add-on months already paid for.
            # ponytail: one extra_posts per subscription, so an add-on bought now also covers prepaid months; store it per payment if that matters.
            db.run("UPDATE subscriptions SET ends_on=%s, price_paid=price_paid+%s, extra_posts=IF(%s, %s, extra_posts) WHERE id=%s",
                   nxt, amount, addon, addon_posts(), sub_id)
        else:
            seats = plan["seats_total"]
            if seats is not None and plan["taken"] >= seats:
                raise Problem("This offer's seats are all taken. Pick another plan.")
            # Switching plans: the old one stops today and the new one starts with this payment.
            db.run("UPDATE subscriptions SET status='cancelled' WHERE student_id=%s AND status='active'", student_id)
            sub_id = db.run("INSERT INTO subscriptions (student_id, plan_id, starts_on, ends_on, price_paid, extra_posts) VALUES (%s,%s,%s,%s,%s,%s)",
                            student_id, plan_id, paid_on, plus_months(paid_on, months), amount, addon_posts() if addon else 0)
        credit = credit_due(student_id) if use_credit else 0
        payment_id = db.run("""
            INSERT INTO payments (student_id, subscription_id, amount, method, paid_on, months_covered, reference, recorded_by, credit_used)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", student_id, sub_id, amount, method, paid_on, months, reference, recorded_by, credit)
        if form_token is not None:
            db.run("UPDATE payments SET form_token=%s WHERE id=%s", form_token, payment_id)
        # Paying again brings a cancelled client back: otherwise they can't log in and the 90-day purge deletes their new posts.
        if student[0]["cancelled_on"] is not None:
            db.run("UPDATE students SET cancelled_on=NULL WHERE user_id=%s", student_id)
            db.run("UPDATE users SET active=TRUE WHERE id=%s", student_id)
        if credit > 0:
            db.run("UPDATE referral_rewards SET given_on=%s, given_payment_id=%s WHERE referrer_id=%s AND given_on IS NULL",
                   paid_on, payment_id, student_id)
        check_referral(student_id, date.today())
        if db.val("SELECT password_hash IS NULL FROM users WHERE id=%s", student_id):
            mailer.invite(student_id)
        return payment_id


def addon_posts():
    """The add-on: this many extra posts a month (setting addon_posts) for addon_price a month."""
    return _setting("addon_posts", 5)


def addon_price():
    return _setting("addon_price", 200)


def _setting(k, fallback):
    v = db.val("SELECT v FROM settings WHERE k=%s", k)
    return fallback if v is None else int(v)


def refund(payment_id):
    """A refunded payment stops counting. Credit spent on it goes back to the referrer's balance. A reward it helped earn
    (not given yet) is re-worked from the payments that remain: kept, resized, or withdrawn if they no longer qualify."""
    with db.tx():
        student_id = _student_of(payment_id)
        db.run("UPDATE payments SET refunded=TRUE WHERE id=%s", payment_id)
        db.run("UPDATE referral_rewards SET given_on=NULL, given_payment_id=NULL WHERE given_payment_id=%s", payment_id)
        _recheck_reward(student_id)


def update(payment_id, amount, method, paid_on, reference):
    """Fixes a typo in a recorded payment. Months covered stays: the plan dates were already set from it."""
    if method not in ("cash", "upi"):
        raise Problem("Method must be cash or UPI.")
    if amount < 0:
        raise Problem("Check the amount.")
    with db.tx():
        student_id = _student_of(payment_id)
        db.run("UPDATE payments SET amount=%s, method=%s, paid_on=%s, reference=%s WHERE id=%s", amount, method, paid_on, reference, payment_id)
        _recheck_reward(student_id)


def _student_of(payment_id):
    sid = db.val("SELECT student_id FROM payments WHERE id=%s", payment_id)
    if sid is None:
        from .posts import NotFound  # Java's single() throws; a 404 is the honest answer
        raise NotFound()
    return sid


def _recheck_reward(student_id):
    """An unspent referral reward follows the student's current payments."""
    base = qualifying_base(student_id, date.today())
    if base is None:
        db.run("DELETE FROM referral_rewards WHERE referred_id=%s AND given_on IS NULL", student_id)
    else:
        db.run("UPDATE referral_rewards SET amount=%s WHERE referred_id=%s AND given_on IS NULL", reward(base), student_id)
    check_referral(student_id, date.today())


def credit_due(student_id):
    """Sum of rewards this student earned as a referrer that are due and not yet spent."""
    return int(db.val("SELECT COALESCE(SUM(amount),0) FROM referral_rewards WHERE referrer_id=%s AND given_on IS NULL", student_id))


def check_referral(referred_id, today):
    """The referral rule: the referred student stayed 3 months, meaning 3 non-refunded payments,
    or a 6-month payment that is 3 months old and not refunded. Reward = 10% of those payments.
    At most 5 new rewards per referrer per calendar month; extras wait for next month (the daily job retries)."""
    referrer = db.val("SELECT referred_by FROM students WHERE user_id=%s", referred_id)
    if referrer is None:
        return
    if db.val("SELECT COUNT(*) FROM referral_rewards WHERE referred_id=%s", referred_id) > 0:
        return
    base = qualifying_base(referred_id, today)
    if base is None:
        return
    first = today.replace(day=1)
    this_month = db.val("SELECT COUNT(*) FROM referral_rewards WHERE referrer_id=%s AND due_on >= %s AND due_on < %s",
                        referrer, first, plus_months(first, 1))
    if this_month >= MAX_REWARDS_PER_MONTH:
        return
    amount = reward(base)
    # IGNORE: the daily job and a payment can race to create the same reward (referred_id is unique); only one notifies.
    made = db.run("INSERT IGNORE INTO referral_rewards (referrer_id, referred_id, amount, due_on) VALUES (%s,%s,%s,%s)",
                  referrer, referred_id, amount, today)
    if not made:
        return
    names = db.row("SELECT a.name referrer, b.name referred FROM users a, users b WHERE a.id=%s AND b.id=%s", referrer, referred_id)
    mailer.notify_admins("referral", f"Referral reward due: ₹{amount} to {names['referrer']}",
                         f"{names['referrer']} earned ₹{amount} credit for referring {names['referred']}. Apply it on their next payment.",
                         "/admin/referrals")


def reward(base):
    return math.floor(base * 0.10 + 0.5)  # Java Math.round: half up


def qualifying_base(referred_id, today):
    """What the reward is worked out from, or None when the referred student doesn't qualify (yet)."""
    paid = db.rows("SELECT amount, months_covered, paid_on FROM payments WHERE student_id=%s AND NOT refunded ORDER BY paid_on, id", referred_id)
    if len(paid) >= 3:
        return sum(p["amount"] for p in paid[:3])
    for p in paid:
        if p["months_covered"] >= 6 and not plus_months(p["paid_on"], 3) > today:
            return p["amount"]
    return None


def Profile(segment, company, job_title, experience, linkedin_status, linkedin_url):  # noqa: N802 - Java record name
    """Who the client is beyond contact details. Students fill college/year/branch; professionals fill company/title/experience.
    A dict with the Java record's field names."""
    if segment not in ("student", "professional"):
        segment = "student"
    if linkedin_status != "new" or (linkedin_url is not None and linkedin_url.strip()):
        linkedin_status = "has_account"
    return {"segment": segment, "company": company, "jobTitle": job_title, "experience": experience,
            "linkedinStatus": linkedin_status, "linkedinUrl": linkedin_url}


Profile.STUDENT = Profile("student", None, None, None, "has_account", None)


def create_student(name, email, phone, college, year, branch, referral_code, profile=None):
    """Turns contact details into a student account (no password yet; the invite goes out with the first payment).
    The referral code only sticks if it belongs to a paying student with a different phone number. Returns the new user id."""
    profile = profile or Profile.STUDENT
    clean_phone = re.sub(r"\D", "", phone)
    if len(clean_phone) < 10:
        raise Problem("Phone needs at least 10 digits.")
    with db.tx():
        referrer = None
        if referral_code is not None and referral_code.strip():
            code = referral_code.strip().upper()
            r = db.rows("SELECT s.user_id, u.phone FROM students s JOIN users u ON u.id=s.user_id WHERE s.ref_code=%s OR s.old_ref_code=%s",
                        code, code)
            if not r:
                raise Problem(f"Referral code {referral_code} doesn't exist.")
            if clean_phone == r[0]["phone"]:
                raise Problem("Self-referral: that code belongs to the same phone number.")
            referrer = r[0]["user_id"]
            if not is_paying(referrer, date.today()):
                raise Problem(f"Referral code {referral_code} belongs to a student who isn't paying right now.")
        uid = db.run("INSERT INTO users (name, email, phone, role) VALUES (%s,%s,%s,'student')", name.strip(), email.strip().lower(), clean_phone)
        db.run("""
            INSERT INTO students (user_id, segment, college, year, branch, company, job_title, experience, linkedin_status, linkedin_url, ref_code, referred_by)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
               uid, profile["segment"], college, year, branch, profile["company"], profile["jobTitle"], profile["experience"],
               profile["linkedinStatus"], profile["linkedinUrl"], ref_code(name, uid), referrer)
        return uid


def is_paying(student_id, on):
    return db.val("SELECT COUNT(*) FROM subscriptions WHERE student_id=%s AND status='active' AND %s BETWEEN starts_on AND ends_on",
                  student_id, on) > 0


def ref_code(name, user_id):
    """FIRSTNAME + 4 digits from the user id, e.g. RAVI6013. Not the phone: the code is shared publicly. A number is added on the rare collision."""
    code = candidate = ref_base(name, user_id)
    n = 2
    while db.val("SELECT COUNT(*) FROM students WHERE ref_code=%s OR old_ref_code=%s", candidate, candidate) > 0:
        candidate, n = code + str(n), n + 1
    return candidate


def ref_base(name, user_id):
    """1000-9999, different for every id below 9000 (7919 is prime, so coprime to 9000), and not in signup order."""
    first = re.sub(r"[^A-Z]", "", (name.split() or [""])[0].upper())
    return (first or "SEENLY") + str((user_id * 7919 + 4271) % 9000 + 1000)


def discount_for(student_id):
    """First-month discount for a referred student who hasn't paid yet."""
    referred = db.val("SELECT referred_by IS NOT NULL FROM students WHERE user_id=%s", student_id)
    paid_before = db.val("SELECT COUNT(*) FROM payments WHERE student_id=%s", student_id) > 0
    return REFERRAL_DISCOUNT if referred and not paid_before else 0
