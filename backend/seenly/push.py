"""Web push (Push.java): a phone or desktop pop-up for every bell notification, even with Sync closed.
Payload encryption is RFC 8291 (aes128gcm, via http_ece/pywebpush), the server's identity is VAPID (RFC 8292).
The key pair is made on first use and kept in settings exactly as the Java app keeps it (vapid_public = base64url raw
point, vapid_private = Crypto-encrypted base64url 32-byte scalar), so keys either app made keep working in the other.
Changing it would cut off every subscribed device."""
import base64
import binascii
import json
import logging
import threading
import time
from urllib.parse import urlsplit

import http_ece
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from pywebpush import WebPushException, webpush

from . import config, crypto, db
from .web import Problem

log = logging.getLogger(__name__)
_lock = threading.Lock()
_vapid = None  # (private key, public key b64url)
_tokens = {}  # VAPID token per push-service origin, reused until an hour before it expires

# Real browser push services only. The endpoint comes from the user, and the server POSTs to it later, so anything else
# (an internal host, another port) would let any logged-in user make the server send requests inside our network.
PUSH_HOSTS = ["fcm.googleapis.com", "android.googleapis.com",  # Chrome, Edge on Android, Samsung
              "updates.push.services.mozilla.com", ".push.apple.com", ".notify.windows.com"]  # Firefox; Safari / iPhone; Edge on Windows


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _d64(s):
    """Strict base64url (padding optional), like Java's URL decoder."""
    s = s.strip()
    return base64.b64decode(s.translate(str.maketrans("-_", "+/")) + "=" * (-len(s) % 4), validate=True)


def _load():
    global _vapid
    with _lock:
        if _vapid is None:
            pub = db.val("SELECT v FROM settings WHERE k='vapid_public'")
            priv = db.val("SELECT v FROM settings WHERE k='vapid_private'")
            if pub is not None and priv is not None:
                key = private_key(_d64(crypto.decrypt(priv)))
            else:
                key = new_key_pair()
                d = key.private_numbers().private_value.to_bytes(32, "big")
                db.run("INSERT INTO settings (k, v) VALUES ('vapid_public', %s), ('vapid_private', %s)",
                       _b64(raw(key.public_key())), crypto.encrypt(_b64(d)))
            _vapid = (key, _b64(raw(key.public_key())))
    return _vapid


def public_key(raw_bytes=None):
    """No argument: what the browser needs to subscribe (applicationServerKey), base64url.
    With raw bytes (0x04|x|y): that point as a key (Java's static Push.publicKey(byte[]))."""
    if raw_bytes is None:
        return _load()[1]
    try:
        return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), bytes(raw_bytes))
    except ValueError as e:
        raise Problem("Bad public key.") from e


def private_key(d):
    try:
        return ec.derive_private_key(int.from_bytes(d, "big"), ec.SECP256R1())
    except ValueError as e:
        raise Problem("Bad private key.") from e


def new_key_pair():
    return ec.generate_private_key(ec.SECP256R1())


def raw(pub):
    """Uncompressed point: 0x04 | x | y."""
    return pub.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def subscribe(user_id, endpoint, p256dh, auth):
    if not allowed_endpoint(endpoint):
        raise Problem("Bad push endpoint.")
    try:
        if len(_d64(p256dh)) != 65 or len(_d64(auth)) != 16:
            raise ValueError
    except (ValueError, binascii.Error, AttributeError) as e:
        raise Problem("Bad push keys.") from e
    # One row per device; a device that changes hands moves to the new user.
    db.run("""INSERT INTO push_subscriptions (user_id, endpoint, p256dh, auth) VALUES (%s,%s,%s,%s)
        ON DUPLICATE KEY UPDATE user_id=VALUES(user_id), p256dh=VALUES(p256dh), auth=VALUES(auth)""", user_id, endpoint, p256dh, auth)


def allowed_endpoint(endpoint):
    if endpoint is None or len(endpoint) > 500 or any(c.isspace() for c in endpoint):
        return False
    try:
        u = urlsplit(endpoint)
        port = u.port
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    return u.scheme == "https" and "@" not in u.netloc and port in (None, 443) \
        and any(host.endswith(h) if h.startswith(".") else host == h for h in PUSH_HOSTS)


def unsubscribe(user_id, endpoint):
    """Turned off on one device (or that device logged out)."""
    db.run("DELETE FROM push_subscriptions WHERE user_id=%s AND endpoint=%s", user_id, endpoint)


def send(user_id, title, body, link):
    """Sends to every device of this user; returns how many devices it tried. Called off the request thread (see mailer),
    except the "send me a test" button. Gone devices are removed."""
    payload = json.dumps({"title": title, "body": body, "url": "/notifications" if link is None else link})
    # Deactivated people keep their devices subscribed (they never logged out there), so check here, like mailer does for email.
    subs = db.rows("SELECT p.id, p.endpoint, p.p256dh, p.auth FROM push_subscriptions p JOIN users u ON u.id=p.user_id"
                   " WHERE p.user_id=%s AND u.active", user_id)
    for s in subs:
        try:
            u = urlsplit(s["endpoint"])
            webpush({"endpoint": s["endpoint"], "keys": {"p256dh": s["p256dh"], "auth": s["auth"]}}, payload, ttl=86400, timeout=15,
                    headers={"Urgency": "normal", "Authorization": f"vapid t={jwt(f'{u.scheme}://{u.netloc}')}, k={public_key()}"})
        except WebPushException as e:
            code = e.response.status_code if e.response is not None else None
            if code in (404, 410):
                db.run("DELETE FROM push_subscriptions WHERE id=%s", s["id"])
            else:
                log.warning("Push to user %s failed: %s %s", user_id, code, e.response.text if e.response is not None else e)
        except Exception as e:
            log.warning("Push to user %s failed: %s", user_id, e)
    return len(subs)


def jwt(audience):
    """VAPID JWT (ES256) for one push service origin, valid 12 hours."""
    now = int(time.time())
    cached = _tokens.get(audience)
    if cached and cached[1] > now + 3600:
        return cached[0]
    exp = now + 12 * 3600
    head = _b64(b'{"typ":"JWT","alg":"ES256"}')
    claims = _b64(f'{{"aud":"{audience}","exp":{exp},"sub":"mailto:{config.MAIL_FROM}"}}'.encode())
    r, s = decode_dss_signature(_load()[0].sign(f"{head}.{claims}".encode("ascii"), ec.ECDSA(hashes.SHA256())))
    token = f"{head}.{claims}.{_b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"  # raw r||s, as JWS wants
    _tokens[audience] = (token, exp)
    return token


def encrypt(plain, ua_public, auth_secret, as_key, salt):
    """RFC 8291 aes128gcm body: salt | record size 4096 | key id length | our one-off public key | ciphertext. One record."""
    return http_ece.encrypt(plain, salt=salt, private_key=as_key, dh=ua_public, auth_secret=auth_secret, version="aes128gcm", rs=4096)
