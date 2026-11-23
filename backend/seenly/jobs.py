"""Background jobs (Jobs.java) and the startup checks from SeenlyApplication.java. start() is called once by main.py."""
import logging
from datetime import date, datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from . import config, db, mailer, messages, payments, posts, publishing, publora, resumes, visits, wins

log = logging.getLogger(__name__)
TZ = "Asia/Kolkata"  # ponytail: one business, one timezone (SeenlyApplication sets it as the JVM default)
scheduler = BackgroundScheduler(timezone=TZ, job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 300})


def daily():
    """8 AM daily: expire lapsed plans, warn about plans ending in 5 days, birthday wishes, re-check referral rewards."""
    today = date.today()
    db.run("UPDATE subscriptions SET status='expired' WHERE status='active' AND ends_on < %s", today)
    visits.purge()
    for r in db.rows("""SELECT s.student_id, u.name, u.phone, pl.name plan FROM subscriptions s
            JOIN users u ON u.id=s.student_id JOIN plans pl ON pl.id=s.plan_id
            WHERE s.status='active' AND s.ends_on=%s""", today + timedelta(days=5)):
        mailer.notify_admins("expiring", f"{r['name']}'s {r['plan']} plan ends in 5 days",
                             f"{r['name']} ({r['phone']}) needs to pay in person before {today + timedelta(days=5)}.",
                             f"/admin/students/{r['student_id']}")
    try:  # a mail or DB hiccup here mustn't skip the referral checks and purge below
        birthdays = messages.wish_birthdays(today)
        if birthdays:
            mailer.notify_admins("birthday", "Birthday today: " + ", ".join(birthdays),
                                 "We sent a wish in their Sync chat. A call or WhatsApp goes a long way too.", "/admin/messages")
    except Exception:
        log.warning("Birthday wishes failed", exc_info=True)
    for sid in db.col("SELECT user_id FROM students WHERE referred_by IS NOT NULL"):
        try:
            payments.check_referral(sid, today)
        except Exception:  # one bad row (or a race with a payment) mustn't skip everyone after it, or the purge below
            log.warning("Referral check failed for student %s", sid, exc_info=True)
    # Offboarding: post history, wins (with their files) and resumes of cancelled students are kept 90 days, then deleted.
    db.run("""DELETE p FROM posts p JOIN students s ON s.user_id=p.student_id
        WHERE s.cancelled_on IS NOT NULL AND s.cancelled_on < %s""", today - timedelta(days=90))
    purged = wins.purge_cancelled_before(today - timedelta(days=90))
    if purged > 0:
        log.info("Deleted %s win(s) of clients cancelled over 90 days ago", purged)
    try:
        resumes.purge_cancelled_before(today - timedelta(days=90))
    except Exception:
        log.warning("Resume purge failed", exc_info=True)


def auto_approve():
    """Every 5 minutes: approve posts whose reply window closed with no reply and no remarks, then schedule them."""
    n = posts.auto_approve_due()
    if n > 0:
        log.info("Auto-approved %s post(s)", n)


def send_scheduled_messages():
    """Every minute: send scheduled messages (festival wishes, reminders) that are due."""
    n = messages.send_due()
    if n > 0:
        log.info("Sent %s scheduled message(s)", n)


def sync_published():
    """Every 15 minutes: ask the provider how scheduled posts whose time has passed went."""
    for r in db.rows("SELECT id, student_id, provider_post_id FROM posts WHERE status='scheduled' AND scheduled_at < %s", datetime.now()):
        pid = r["id"]
        try:
            p = posts.get(pid)
            status = publora.status(publishing.ready(r["student_id"]), r["provider_post_id"])
            if status == "published":
                db.run("UPDATE posts SET status='published' WHERE id=%s", pid)
                mailer.notify(p["student_id"], "published", f"Your post is live: {p['title']}", f"/app/posts/{pid}")
            elif status.startswith("failed:"):
                posts.fail(p, status[7:])
        except Exception as e:
            log.warning("Status check for post %s failed: %s", pid, e)


def check_new_connections():
    """Every 10 minutes: pick up clients who just connected from their link, so admin doesn't have to press Refresh."""
    for sid in db.col("SELECT student_id FROM publishing_accounts WHERE linkedin_status='link_sent' AND connect_opened_at IS NOT NULL"):
        try:
            publishing.refresh(sid)
        except Exception as e:
            log.warning("Connection check for student %s failed: %s", sid, e)


def check_connections():
    """Hourly: refresh LinkedIn status for students with posts in the next 7 days, so expiry shows up before it bites."""
    now = datetime.now()
    for sid in db.col("""
            SELECT DISTINCT a.student_id FROM publishing_accounts a JOIN posts p ON p.student_id=a.student_id
            WHERE p.status IN ('pending_approval','approved','scheduled') AND p.scheduled_at BETWEEN %s AND %s
            AND (a.provider_user_id IS NOT NULL OR a.api_key_enc IS NOT NULL)
            UNION SELECT student_id FROM publishing_accounts WHERE linkedin_status='link_sent' AND provider_user_id IS NOT NULL""",
                      now, now + timedelta(days=7)):
        try:
            publishing.refresh(sid)
        except Exception as e:
            log.warning("Connection check for student %s failed: %s", sid, e)


def production_checks():
    """Without dev mode, refuse to start with a base URL that isn't https (links in emails, Secure cookies and the posting
    provider's image fetches all depend on it), and shout if emails would only be logged."""
    if config.DEV:
        return
    if not config.BASE_URL.startswith("https://"):
        raise RuntimeError(f"SEENLY_BASE_URL must be your public https address, e.g. https://sync.example.in (now: {config.BASE_URL})")
    if not mailer.on():
        log.error("MAILJET_API_KEY / MAILJET_SECRET_KEY are not set: sign-up, password and invite emails will NOT be sent, only logged.")


def first_admin():
    """Production bootstrap: with no admin in the DB, create one from SEENLY_ADMIN_EMAIL and send an invite."""
    if db.val("SELECT COUNT(*) FROM users WHERE role='admin'") > 0:
        return
    email = config.FIRST_ADMIN_EMAIL
    if not email.strip():
        log.warning("No admin user yet. Set SEENLY_ADMIN_EMAIL and restart to create one.")
        return
    db.run("INSERT INTO users (name, email, role) VALUES ('Admin', %s, 'admin')", email)
    mailer.invite(db.val("SELECT id FROM users WHERE email=%s", email))
    log.warning("Created admin %s and sent an invite (link is also in the log if Mailjet is off).", email)


def _every(fn, seconds, initial):
    scheduler.add_job(fn, "interval", seconds=seconds, next_run_time=datetime.now().astimezone() + timedelta(seconds=initial), id=fn.__name__)


def start():
    production_checks()
    first_admin()
    if scheduler.running:
        return
    # 5-field crontab; a Spring 6-field value (seconds first) from the Java app's env also works, its seconds dropped.
    scheduler.add_job(daily, CronTrigger.from_crontab(" ".join(config.DAILY_CRON.split()[-5:]), timezone=TZ), id="daily")
    _every(auto_approve, 300, 30)
    _every(send_scheduled_messages, 60, 45)
    _every(sync_published, 900, 60)
    _every(check_new_connections, 600, 90)
    _every(check_connections, 3600, 120)
    scheduler.start()
