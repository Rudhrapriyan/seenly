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


def referral_click(visitor, referrer_id, ip, user_agent):
    """Logs a referral link open and says whether it counts. Link-preview crawlers (WhatsApp, LinkedIn...) don't count,
    nor does the same IP opening the same link again within 10 minutes (cookieless repeats, curl loops).
    The location lookup runs on its own threads, so the redirect doesn't wait for it."""
    if is_bot(user_agent):
        return False
    if db.val("SELECT COUNT(*) FROM visits WHERE kind='ref_click' AND referrer_id=%s AND ip=%s AND created_at > NOW() - INTERVAL 10 MINUTE",
              referrer_id, ip) > 0:
        return False
    vid = db.run("INSERT INTO visits (visitor, kind, referrer_id, browser, ip) VALUES (%s,'ref_click',%s,%s,%s)",
                 visitor, referrer_id, browser(user_agent), ip)

    def look():
        where = location(ip)
        if where is not None:
            db.run("UPDATE visits SET location=%s WHERE id=%s", where, vid)
    _lookups.submit(look)
    return True


def is_bot(ua):
    return ua is None or not ua.strip() or _BOT.search(ua) is not None


