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


