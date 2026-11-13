"""The post workflow from the brief (Posts.java):
draft → pending_approval → approved → scheduled → published, with changes_requested and failed branches."""
import threading
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from . import activity, config, db, mailer, publishing, publora
from .publishing import ym
from .web import Problem

NEXT = {
    "draft": {"pending_approval"},
    "pending_approval": {"approved", "changes_requested"},
    "changes_requested": {"pending_approval", "approved"},  # students may approve while we're editing
    "approved": {"scheduled", "failed"},
    "scheduled": {"published", "failed"},
    "failed": {"scheduled", "failed", "pending_approval"},  # pending: staff changed the text after a failure
    "published": set(),
}

# Staff may edit text, image and date only before approval, or after a Publora failure.
EDITABLE = {"draft", "pending_approval", "changes_requested", "failed"}

IST = ZoneInfo("Asia/Kolkata")  # the Java app's default zone


class NotFound(HTTPException):
    """404 (Java's Posts.NotFound)."""

    def __init__(self):
        super().__init__(404, "Not found")


def get(id):
    p = db.row("SELECT p.*, u.name student_name FROM posts p JOIN users u ON u.id=p.student_id WHERE p.id=%s", id)
    if p is None:
        raise NotFound()
    return p


def save(id, student_id, title, body, at, image_path, editor):
    """Creates or edits a post. Returns its id. An edit after changes_requested goes back to the student."""
    with db.tx():
        if id is None:
            new_id = db.run("INSERT INTO posts (student_id, title, body, scheduled_at, image_path, created_by) VALUES (%s,%s,%s,%s,%s,%s)",
                            student_id, title, body, at, image_path, editor)
            _version(new_id, body, editor)
            return new_id
        p = get(id)
        status = p["status"]
        if status not in EDITABLE:
            raise Problem(f"A post that is {status} can't be edited.")
        db.run("UPDATE posts SET title=%s, body=%s, scheduled_at=%s, image_path=COALESCE(%s, image_path) WHERE id=%s",
               title, body, at, image_path, id)
        changed = body != p["body"]
        if changed:
            _version(id, body, editor)
        # Back to the student after feedback; a changed pending post restarts their reply window.
        if status == "changes_requested" or (status == "pending_approval" and (changed or at != p["scheduled_at"])):
            send_for_approval(id, editor)
        # They approved other words: new text or image after a failure needs their approval again. A new date alone doesn't.
        if status == "failed" and (changed or image_path is not None):
            db.run("UPDATE posts SET approved_at=NULL, approved_via=NULL WHERE id=%s", id)
            send_for_approval(id, editor)
        return id


def send_for_approval(id, actor):
    """Sends a post to the student. They get at least auto_approve_hours to reply; if they neither approve nor
    leave remarks by auto_approve_at, it is approved automatically and goes out as scheduled."""
    _send_for_approval(id, actor, True)


