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


def plan_views(visitor, referrer_id, page, views, user_agent):
    """Seconds per plan, e.g. "Growth:42:1" (name, seconds, tapped). Beacons from the same visitor, page and plan
    within a day add up in one row, so tab switches don't split a visit. Only plans that exist; capped at an hour.
    No IP stored: browser only, as the privacy policy says."""
    plans = db.col("SELECT name FROM plans")
    b, pg = browser(user_agent), None if page is None else page[:100]
    for v in views[:20]:
        p = v.split(":")
        while p and p[-1] == "":  # Java's split drops trailing empties
            p.pop()
        if len(p) != 3 or p[0] not in plans or not re.fullmatch(r"[0-9]{1,6}", p[1]):
            continue
        secs, tapped = min(int(p[1]), 3600), p[2] == "1"
        merged = db.run("""
            UPDATE visits SET secs=LEAST(secs+%s, 3600), tapped=tapped OR %s, referrer_id=COALESCE(%s, referrer_id)
            WHERE visitor=%s AND kind='plan_view' AND plan=%s AND page<=>%s AND created_at > NOW() - INTERVAL 1 DAY""",
                        secs, tapped, referrer_id, visitor, p[0], pg)
        if merged == 0:
            db.run("INSERT INTO visits (visitor, kind, referrer_id, plan, secs, tapped, page, browser) VALUES (%s,'plan_view',%s,%s,%s,%s,%s,%s)",
                   visitor, referrer_id, p[0], secs, tapped, pg, b)


def purge():
    """IPs are only needed for the 10-minute repeat check; visits that never became an enquiry or sign-up go after 180 days."""
    db.run("UPDATE visits SET ip=NULL WHERE ip IS NOT NULL AND created_at < NOW() - INTERVAL 1 DAY")
    db.run("""DELETE FROM visits WHERE created_at < NOW() - INTERVAL 180 DAY
        AND visitor NOT IN (SELECT visitor FROM enquiries WHERE visitor IS NOT NULL)
        AND visitor NOT IN (SELECT visitor FROM students WHERE visitor IS NOT NULL)""")


def for_visitor(visitor):
    """What this visitor did before writing in, oldest first."""
    if not valid(visitor):
        return []
    return db.rows("SELECT v.*, u.name referrer FROM visits v LEFT JOIN users u ON u.id=v.referrer_id WHERE v.visitor=%s ORDER BY v.id", visitor)


def clicks_for(referrer_id):
    """Each open of a client's referral link: browser, place, and what came of it. Only what happened after that open
    and under that client's code counts, so a visitor who opened two clients' links isn't credited to both."""
    return db.rows("""
        SELECT v.created_at, v.browser, v.location,
          (SELECT GROUP_CONCAT(CONCAT(p.plan, ' ', p.secs, 's', IF(p.tapped, ' (tapped)', '')) ORDER BY p.id SEPARATOR ', ')
             FROM visits p WHERE p.visitor=v.visitor AND p.kind='plan_view' AND p.referrer_id=v.referrer_id AND p.id > v.id) plans,
          (SELECT MIN(e.id) FROM enquiries e WHERE e.visitor=v.visitor AND e.created_at >= v.created_at
             AND (e.referral_code=r.ref_code OR e.referral_code=r.old_ref_code)) enquiry_id,
          (SELECT MIN(st.user_id) FROM students st WHERE st.visitor=v.visitor AND st.referred_by=v.referrer_id) student_id
        FROM visits v JOIN students r ON r.user_id=v.referrer_id
        WHERE v.referrer_id=%s AND v.kind='ref_click' ORDER BY v.id DESC LIMIT 100""", referrer_id)


def browser(ua):
    """"Chrome on Android", "Safari on iPhone". Order matters: Edge, Opera and Samsung all say Chrome too."""
    if ua is None or not ua.strip():
        return None
    b = ("Edge" if "Edg/" in ua else "Opera" if "OPR/" in ua else "Samsung Internet" if "SamsungBrowser" in ua
         else "Firefox" if "Firefox/" in ua or "FxiOS" in ua else "Chrome" if "Chrome/" in ua or "CriOS" in ua
         else "Safari" if "Safari/" in ua else "Other browser")
    os_ = ("Android" if "Android" in ua else "iPhone" if "iPhone" in ua else "iPad" if "iPad" in ua
           else "Windows" if "Windows" in ua else "Mac" if "Mac OS X" in ua else "Chromebook" if "CrOS" in ua
           else "Linux" if "Linux" in ua else None)
    return b if os_ is None else f"{b} on {os_}"


# ponytail: one lookup per referral click; cache by IP or use a local GeoLite DB if clicks pass ~1000/day.
def location(ip):
    """"Chennai, Tamil Nadu, India" from ipapi.co (free tier, 1000/day). None for private IPs or any failure."""
    try:
        a = ipaddress.ip_address(ip)
        if a.is_loopback or a.is_private or a.is_link_local:
            return None
        res = httpx.get(f"https://ipapi.co/{a}/json/", headers={"User-Agent": "seenly/1.0"}, timeout=httpx.Timeout(5, connect=3))
        if res.status_code != 200:
            return None
        n = res.json()
        if n.get("error") is True:
            return None
        parts = []
        for f in ("city", "region", "country_name"):
            s = n.get(f)
            s = "" if s is None else str(s)
            if s.strip() and s not in parts:
                parts.append(s)
        return ", ".join(parts) if parts else None
    except Exception:
        return None
