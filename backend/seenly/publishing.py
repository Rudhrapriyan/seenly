"""Each student's Seenly-owned posting account: login email, key, LinkedIn connection, monthly cap, offboarding (Publishing.java).
Admin-facing failures (Java's IllegalStateException) are RuntimeError; user-facing ones are Problem."""
import logging
import uuid
from datetime import date, datetime, timedelta

from . import crypto, db, publora
from .web import Problem

log = logging.getLogger(__name__)


def ym(m):
    """A month (Java YearMonth) from a date/datetime, a (year, month) tuple or "YYYY-MM".
    Returns (first day, first day of the next month, "YYYY-MM")."""
    if isinstance(m, str):
        y, mo = (int(x) for x in m.split("-")[:2])
    elif isinstance(m, (date, datetime)):
        y, mo = m.year, m.month
    else:
        y, mo = m
    start = datetime(y, mo, 1)
    end = datetime(y + mo // 12, mo % 12 + 1, 1)
    return start, end, f"{y:04d}-{mo:02d}"


def workspace():
    return publora.workspace()


def get(student_id):
    ensure(student_id)
    return db.row("SELECT * FROM publishing_accounts WHERE student_id=%s", student_id)


def ensure(student_id):
    """Creates the row on first use. Email = team inbox plus-addressed with the referral code."""
    if db.val("SELECT COUNT(*) FROM publishing_accounts WHERE student_id=%s", student_id) > 0:
        return
    code = db.val("SELECT ref_code FROM students WHERE user_id=%s", student_id)
    inbox = db.val("SELECT v FROM settings WHERE k='posting_inbox'")
    if inbox is None:
        inbox = "seenly.posts@gmail.com"
    at = inbox.index("@")
    email = (inbox[:at] + "+" + code + inbox[at:]).lower()
    db.run("INSERT INTO publishing_accounts (student_id, login_email) VALUES (%s,%s)", student_id, email)


def set_key(student_id, key):
    key = key.strip()
    if len(key) < 8:
        raise Problem("That doesn't look like an API key.")
    ensure(student_id)
    db.run("UPDATE publishing_accounts SET api_key_enc=%s, api_key_last4=%s WHERE student_id=%s",
           crypto.encrypt(key), key[-4:], student_id)


def connect_link(student_id):
    """Workspace mode: creates the provider account if needed and returns a fresh connect link token."""
    if not publora.workspace():
        raise Problem("Connect links need the provider's Workspace access (set POSTING_WORKSPACE_KEY). "
                      "Until then, connect LinkedIn from the provider dashboard for this account, then press Refresh status.")
    a = get(student_id)
    user_id = a["provider_user_id"]
    if user_id is None:
        name = db.val("SELECT name FROM users WHERE id=%s", student_id)
        user_id = publora.create_user(a["login_email"], name)
        db.run("UPDATE publishing_accounts SET provider_user_id=%s WHERE student_id=%s", user_id, student_id)
    # The client only ever sees our link; it forwards to the provider's page server-side.
    token = uuid.uuid4().hex
    db.run("""UPDATE publishing_accounts SET connect_token=%s, connect_url=%s, connect_expires_at=%s, connect_opened_at=NULL,
        linkedin_status=IF(linkedin_status='connected', linkedin_status, 'link_sent') WHERE student_id=%s""",
           token, publora.connect_url(user_id), datetime.now() + timedelta(days=7), student_id)
    return token


def refresh(student_id):
    """Reads the LinkedIn connection from the provider and stores its id verbatim."""
    a = get(student_id)
    if a["provider_user_id"] is None and a["api_key_enc"] is None:
        raise Problem("Generate a connect link first." if publora.workspace() else "Set this account's API key first.")
    c = publora.linkedin(_account(a))
    now = datetime.now()
    db.run("""UPDATE publishing_accounts SET linkedin_platform_id=%s, linkedin_status=%s, last_checked_at=%s,
        connected_at=IF(%s='connected' AND connected_at IS NULL, %s, connected_at) WHERE student_id=%s""",
           c["linkedinId"], c["status"], now, c["status"], now, student_id)
    return c["status"]


def ready(student_id):
    """Raises with an admin-facing reason when the student can't be posted for."""
    a = get(student_id)
    if a["provider_user_id"] is None and a["api_key_enc"] is None:
        raise RuntimeError("No posting account key set for this student.")
    if a["linkedin_status"] != "connected" or a["linkedin_platform_id"] is None:
        st = "null" if a["linkedin_status"] is None else a["linkedin_status"].replace("_", " ")
        raise RuntimeError(f"LinkedIn is {st} for this student. Send a connect link, then Refresh status.")
    return _account(a)


def linkedin_id(student_id):
    return get(student_id)["linkedin_platform_id"]


def check_quota(student_id, m):
    """Provider cap, checked after the plan limit: scheduled + published posts in that calendar month."""
    quota = get(student_id)["monthly_quota"]
    used = sent_in(student_id, m)
    if used >= quota:
        raise RuntimeError(f"Posting cap reached: {used}/{quota} posts already scheduled for {ym(m)[2]}. Move this post to another month.")


def sent_in(student_id, m):
    start, end, _ = ym(m)
    return db.val("""SELECT COUNT(*) FROM posts WHERE student_id=%s AND status IN ('scheduled','published')
        AND scheduled_at >= %s AND scheduled_at < %s""", student_id, start, end)


def offboard(student_id):
    """Cancelled student: delete the key, detach the provider account, stop the plan, block login.
    Post history is deleted 90 days later by the daily job. Returns a note for anything admin must still do by hand."""
    a = get(student_id)
    note = "Done. Post history is kept for 90 days, then deleted."
    # Pull scheduled posts first so nothing goes out after they leave.
    for group_id in db.col("SELECT provider_post_id FROM posts WHERE student_id=%s AND status='scheduled' AND provider_post_id IS NOT NULL",
                           student_id):
        try:
            publora.delete(_account(a), group_id)
        except Exception as e:
            log.warning("Removing scheduled post %s failed: %s", group_id, e)
            note += f" Could not remove scheduled post {group_id} from the provider; delete it there by hand."
    if a["provider_user_id"] is not None:
        try:
            publora.detach(a["provider_user_id"])
        except Exception as e:
            log.warning("Detaching provider account for student %s failed: %s", student_id, e)
            note = f"Saved, but detaching the provider account failed: {e}"
    if a["linkedin_platform_id"] is not None:
        # The provider API can't remove a single LinkedIn connection, so this one step stays manual.
        note += f" Remove the LinkedIn connection in the provider dashboard for {a['login_email']}."
    db.run("""UPDATE publishing_accounts SET api_key_enc=NULL, api_key_last4=NULL, provider_user_id=NULL,
        linkedin_platform_id=NULL, linkedin_status='not_connected' WHERE student_id=%s""", student_id)
    db.run("UPDATE posts SET status='failed', error='Student cancelled' WHERE student_id=%s AND status IN ('approved','scheduled')", student_id)
    db.run("UPDATE subscriptions SET status='cancelled' WHERE student_id=%s AND status='active'", student_id)
    db.run("UPDATE students SET cancelled_on=%s WHERE user_id=%s", date.today(), student_id)
    db.run("UPDATE users SET active=FALSE WHERE id=%s", student_id)
    return note


def _account(a):
    enc = a["api_key_enc"]
    return publora.Account(a["provider_user_id"], None if enc is None else crypto.decrypt(enc))
