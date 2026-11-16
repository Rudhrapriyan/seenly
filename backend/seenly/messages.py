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


