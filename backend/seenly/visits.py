"""Anonymous public-site visits, keyed by the seenly_vid cookie (Visits.java): referral link opens (browser and rough location)
and how long each plan was on screen. Linked to an enquiry or sign-up once that visitor writes in."""
import ipaddress
import re
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx

from . import db

COOKIE = "seenly_vid"
# Own small pool: the lookup blocks for a few seconds and must not tie up the shared one.
_lookups = ThreadPoolExecutor(max_workers=2, thread_name_prefix="visits")
_BOT = re.compile(r"(bot|crawl|spider|preview|facebookexternalhit|whatsapp|slack|telegram|discord|skype|curl|wget|python|java/|okhttp|headless)",
                  re.I)


def valid(visitor):
    return visitor is not None and re.fullmatch(r"[0-9a-f]{32}", visitor) is not None


def new_visitor():
    return uuid.uuid4().hex


