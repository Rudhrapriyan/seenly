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


