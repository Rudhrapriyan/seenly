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


