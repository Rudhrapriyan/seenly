"""Wins: what a client tells their writer (a certificate, a project, a score) (Wins.java). Append-only for the client, so the
team sees every version. Also works out the streak, level and badges shown to the client.
Files are UploadFiles; they are private blobs: never at /uploads, they go out only through the checked routes."""
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from . import blobs, db
from .web import Problem

KINDS = {"certificate": "Certificate", "project": "Project", "internship": "Internship or job", "score": "Score or result",
         "award": "Award or rank", "event": "Event or talk", "other": "Something else"}

STATUS = {"sent": "Sent", "seen": "Your writer has it", "used": "In a post"}

LEVELS = [(0, "Getting started"), (3, "On the radar"), (8, "Rising"), (15, "Standout"), (30, "Top of the feed")]  # (wins needed, name)

MAX_FILES = 6
TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/heic": ".heic", "application/pdf": ".pdf"}


def _plain(d):
    """BigDecimal.stripTrailingZeros().toPlainString()"""
    return format(d.normalize(), "f")


