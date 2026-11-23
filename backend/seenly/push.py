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


