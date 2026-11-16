"""The chat between a client and the team, plus the team's messages to many clients at once (reminders, birthday wishes)
(Messages.java)."""
import calendar
import logging
from datetime import date, datetime

from . import db, mailer
from .web import Problem

log = logging.getLogger(__name__)

BIRTHDAY_DEFAULT = "Happy birthday, {name}! 🎉 Wishing you a brilliant year ahead from all of us at Sync."


def problem(body):
    """What's wrong with a message, or None."""
    return "A message can't be empty or over 2000 characters." if body is None or not body.strip() or len(body.strip()) > 2000 else None


def open(student_id, as_client, mark_read):  # noqa: A001 - Java name
    """The whole thread, oldest first. mark_read: the other side's messages count as read (seen by the client, or
    handled by someone on the team who can reply; a view-only look mustn't clear "waiting for a reply")."""
    if mark_read:
        db.run("UPDATE messages SET read_at=%s WHERE student_id=%s AND from_client=%s AND read_at IS NULL",
               datetime.now(), student_id, not as_client)
    return db.rows("SELECT m.*, u.name sender FROM messages m LEFT JOIN users u ON u.id=m.sender_id WHERE m.student_id=%s ORDER BY m.id",
                   student_id)


def from_client(student_id, body):
    _insert(student_id, True, student_id, body, None)


def from_team(student_id, sender_id, body, batch_id=None):
    """A team message (sender_id None = the app). The client gets a bell and an email.
    batch_id: the scheduled_messages row this copy belongs to, so its "seen by" can be counted."""
    _insert(student_id, False, sender_id, body, batch_id)
    mailer.notify(student_id, "message", "New message from Sync: " + (body[:80] + "…" if len(body) > 80 else body), "/app/messages")


def _insert(student_id, from_client_, sender_id, body, batch_id):
    p = problem(body)
    if p is not None:
        raise Problem(p)
    db.run("INSERT INTO messages (student_id, from_client, sender_id, body, batch_id, created_at) VALUES (%s,%s,%s,%s,%s,%s)",
           student_id, from_client_, sender_id, body.strip(), batch_id, datetime.now())


def broadcast(audience, sender_id, body):
    """One message to every client in the audience, right now. Kept as a sent batch, so it shows with "seen by". Returns how many."""
    _check(audience, body)
    now = datetime.now()
    batch = db.run("INSERT INTO scheduled_messages (audience, body, send_at, sent_at, created_by) VALUES (%s,%s,%s,%s,%s)",
                   audience, body.strip(), now, now, sender_id)
    return _deliver(batch, audience, sender_id, body)


def _check(audience, body):
    if audience not in ("active", "all"):
        raise Problem("Pick who gets it.")
    if problem(body) is not None:
        raise Problem(problem(body))


def _deliver(batch_id, audience, sender_id, body):
    """"active" = plan running today, "all" = everyone not cancelled. One client failing doesn't stop the rest; records how many got it."""
    ids = db.col("""
        SELECT s.user_id FROM students s JOIN users u ON u.id=s.user_id WHERE s.cancelled_on IS NULL AND u.active
        AND (%s='all' OR EXISTS (SELECT 1 FROM subscriptions x WHERE x.student_id=s.user_id AND x.status='active' AND %s BETWEEN x.starts_on AND x.ends_on))""",
                 audience, date.today())
    sent = 0
    for sid in ids:
        try:
            from_team(sid, sender_id, body, batch_id)
            sent += 1
        except Exception as e:
            log.warning("Message %s to client %s failed: %s", batch_id, sid, e)
    db.run("UPDATE scheduled_messages SET sent_count=%s WHERE id=%s", sent, batch_id)
    return sent


def schedule(id, audience, body, send_at, by):
    """Schedule a message to many clients (festival wishes, reminders). id None = new; otherwise edits one not sent yet."""
    _check(audience, body)
    if send_at is None or not send_at > datetime.now():
        raise Problem("Pick a date and time in the future.")
    if id is None:
        db.run("INSERT INTO scheduled_messages (audience, body, send_at, created_by) VALUES (%s,%s,%s,%s)", audience, body.strip(), send_at, by)
    elif db.run("UPDATE scheduled_messages SET audience=%s, body=%s, send_at=%s WHERE id=%s AND sent_at IS NULL",
                audience, body.strip(), send_at, id) == 0:
        raise Problem("That message has already gone out, so it can't be changed.")


def unschedule(id):
    if db.run("DELETE FROM scheduled_messages WHERE id=%s AND sent_at IS NULL", id) == 0:
        raise Problem("That message has already gone out.")


def scheduled():
    """Upcoming first (soonest first), then the last 20 sent, each with how many have seen it and who."""
    q = """SELECT m.*, u.name author, (SELECT COUNT(*) FROM messages x WHERE x.batch_id=m.id AND x.read_at IS NOT NULL) seen
        FROM scheduled_messages m LEFT JOIN users u ON u.id=m.created_by WHERE """
    rows = db.rows(q + "m.sent_at IS NULL ORDER BY m.send_at")
    sent = db.rows(q + "m.sent_at IS NOT NULL ORDER BY m.sent_at DESC LIMIT 20")
    if sent:
        # All recipients in one query, not one per batch. Not seen first: that's who the team may want to call.
        by_batch = {}
        for r in db.rows("""SELECT x.batch_id, x.student_id, u.name, x.read_at FROM messages x JOIN users u ON u.id=x.student_id
                WHERE x.batch_id IN %s ORDER BY x.read_at IS NOT NULL, u.name""", tuple(m["id"] for m in sent)):
            by_batch.setdefault(r["batch_id"], []).append(r)
        for m in sent:
            m["recipients"] = by_batch.get(m["id"], [])
    return rows + sent


def send_due():
    """Sends every scheduled message that's due. Claims each row first, so two runs can't both send it. Returns how many went out."""
    sent = 0
    for mid in db.col("SELECT id FROM scheduled_messages WHERE sent_at IS NULL AND send_at <= %s ORDER BY send_at", datetime.now()):
        if db.run("UPDATE scheduled_messages SET sent_at=%s WHERE id=%s AND sent_at IS NULL", datetime.now(), mid) == 0:
            continue
        # Re-read after claiming: an edit made between the SELECT above and the claim must be what goes out.
        m = db.row("SELECT audience, body, created_by FROM scheduled_messages WHERE id=%s", mid)
        _deliver(mid, m["audience"], m["created_by"], m["body"])
        sent += 1
    return sent


def birthday_text():
    v = db.val("SELECT v FROM settings WHERE k='birthday_message'")
    return v if v is not None and v.strip() else BIRTHDAY_DEFAULT


def set_birthday_text(text):
    if problem(text) is not None:
        raise Problem(problem(text))
    if len(text.strip()) > 500:
        raise Problem("Keep the birthday wish under 500 characters.")
    db.run("INSERT INTO settings (k, v) VALUES ('birthday_message', %s) ON DUPLICATE KEY UPDATE v=VALUES(v)", text.strip())


def birthday_wish(template, full_name):
    """The wish with {name} filled in (first name)."""
    return template.replace("{name}", (full_name.split() or [""])[0])


def wish_birthdays(today):
    """Today's birthdays get a wish in their chat, once a year each. Names of who was wished, for the team."""
    rows = db.rows("""
        SELECT u.id, u.name FROM students s JOIN users u ON u.id=s.user_id
        WHERE s.cancelled_on IS NULL AND u.active AND DATE_FORMAT(s.dob, '%%m-%%d') IN %s
        AND (s.birthday_wished_on IS NULL OR YEAR(s.birthday_wished_on) < %s)""", tuple(birthday_keys(today)), today.year)
    template = birthday_text()
    wished = []
    for r in rows:
        # Claim first: two runs at once can't both wish.
        if db.run("UPDATE students SET birthday_wished_on=%s WHERE user_id=%s AND (birthday_wished_on IS NULL OR YEAR(birthday_wished_on) < %s)",
                  today, r["id"], today.year) == 0:
            continue
        try:  # one failure mustn't cost everyone after them their wish: the job only runs once a day
            from_team(r["id"], None, birthday_wish(template, r["name"]))
            wished.append(r["name"])
        except Exception as e:
            # Stays claimed: the wish may already be in their chat, and a duplicate is worse than a missed one.
            log.warning("Birthday wish for client %s failed: %s", r["id"], e)
    return wished


def birthday_keys(today):
    """"MM-dd" birthdays to wish today. 29 Feb birthdays are wished on 28 Feb in years without one."""
    key = f"{today.month:02d}-{today.day:02d}"
    return [key, "02-29"] if key == "02-28" and not calendar.isleap(today.year) else [key]
