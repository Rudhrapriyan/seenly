"""Every notification is a bell row, a web push to the user's devices (see push) and an email (Mailer.java).
Email goes out through Mailjet's Send API on a background thread so forms stay fast."""
import base64
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import httpx

from . import config, db, push

log = logging.getLogger(__name__)
# Spring's applicationTaskExecutor: 8 threads.
executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="mailer")


def on():
    """True when Mailjet keys are set. Without them, emails are written to the log instead."""
    return bool(config.MAILJET_KEY.strip() and config.MAILJET_SECRET.strip())


def notify(user_id, type, message, link):
    db.run("INSERT INTO notifications (user_id, type, message, link) VALUES (%s,%s,%s,%s)", user_id, type, message, link)
    _push_later(user_id, message, link)
    to = db.val("SELECT email FROM users WHERE id=%s AND active", user_id)
    if to is not None:
        email(to, "Sync: " + message, message + ("" if link is None else "\n\n" + config.BASE_URL + link))


def notify_admins(type, message, body, link):
    """Bell for every admin; one email to the admin notification address from settings."""
    for uid in db.col("SELECT id FROM users WHERE role='admin' AND active"):
        db.run("INSERT INTO notifications (user_id, type, message, link) VALUES (%s,%s,%s,%s)", uid, type, message, link)
        _push_later(uid, message, link)
    to = db.val("SELECT v FROM settings WHERE k='admin_email'") or ""
    if not to.strip():
        to = db.val("SELECT email FROM users WHERE role='admin' AND active ORDER BY id LIMIT 1") or ""
    if to.strip():
        email(to, "Sync: " + message, (message if body is None else body) + ("" if link is None else "\n\n" + config.BASE_URL + link))


def _push_later(user_id, message, link):
    """Off the request thread: push services can be slow, and a failure must never break the action that caused it."""
    def run():
        try:
            push.send(user_id, "Sync", message, link)
        except Exception as e:
            log.warning("Push to user %s failed: %s", user_id, e)
    executor.submit(run)


def invite(user_id):
    """One-time set-password link, valid for 48 hours. Used for students and staff alike."""
    _password_link(user_id, 48, "Your Sync login", "Set your password here (valid for 48 hours):")


def reset_password(user_id):
    """Forgot password: same one-time link, shorter life."""
    _password_link(user_id, 1, "Reset your Sync password",
                   "Someone asked to reset your password. If it was you, set a new one here (valid for 1 hour):")


def verify_email(user_id):
    """Sign-up: prove the email is yours. Valid for 24 hours."""
    _token_link(user_id, 24, "/verify-email", "Confirm your Sync email",
                "Thanks for signing up. Confirm your email to start using your account (link valid for 24 hours):")


def _password_link(user_id, hours, subject, intro):
    _token_link(user_id, hours, "/set-password", subject, intro)


def _token_link(user_id, hours, path, subject, intro):
    token = base64.urlsafe_b64encode(os.urandom(32)).rstrip(b"=").decode()
    db.run("INSERT INTO invite_tokens (token, user_id, expires_at) VALUES (%s,%s,%s)",
           token, user_id, datetime.now() + timedelta(hours=hours))
    u = db.row("SELECT name, email FROM users WHERE id=%s", user_id)
    email(u["email"], subject, f"Hi {u['name']},\n\n{intro}\n{config.BASE_URL}{path}?token={token}\n\nTeam Sync")


def email(to, subject, body):
    if not on():
        log.warning("Mailjet not configured, email not sent.\nTo: %s\nSubject: %s\n%s", to, subject, body)
        return
    msg = {"From": {"Email": config.MAIL_FROM, "Name": "Sync"}, "To": [{"Email": to}], "Subject": subject, "TextPart": body}

    def run():
        try:
            httpx.post("https://api.mailjet.com/v3.1/send", json={"Messages": [msg]},
                       auth=(config.MAILJET_KEY, config.MAILJET_SECRET), timeout=30).raise_for_status()
        except Exception as e:
            log.error("Email to %s failed: %s", to, e)
    executor.submit(run)
