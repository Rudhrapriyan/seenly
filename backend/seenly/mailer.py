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


