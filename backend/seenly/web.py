"""Shared web plumbing: the logged-in user, permissions (Perms.java), rate limits and the Guard filter
(Security.java), the activity-log middleware, and the error/redirect conventions every route uses.

Conventions for routes (all under /api, same paths as the Java app):
- GET page handlers return the page's model as a dict (what Thymeleaf got as model attributes).
- POST handlers take Form(...) fields like Java's @RequestParam and return go("/next/page", ok="Saved.")
  (the Java "redirect:" + flash attributes). raise Problem("message") is Java's IllegalArgumentException:
  the form stays put and shows the message.
"""
import hashlib
import json
import time
from collections import defaultdict, deque
from threading import Lock
from urllib.parse import parse_qs

import bcrypt
import pymysql
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from itsdangerous import BadSignature, TimestampSigner

from . import activity, config, db

MODULES = ["enquiries", "students", "plans", "payments", "posts", "referrals", "settings"]
REMEMBER = "sync_remember"
REMEMBER_AGE = 30 * 24 * 3600


class Problem(Exception):
    """A rule the user broke: shown as a message on the form they sent (Java's IllegalArgumentException)."""


def go(path, **flash):
    """Java's "redirect:path" with flash attributes (ok=..., error=..., anything else the next page shows)."""
    return {"redirect": path, **flash}


def failed(request: Request):
    """Mark a POST as failed so it stays out of the activity log (Java's req.setAttribute("failed", true))."""
    request.state.failed = True


def ip(request: Request):
    return request.client.host if request.client else None


# ---------- passwords and the logged-in user ----------

def hash_password(pw: str) -> str:
    # $2a$ like Spring's BCryptPasswordEncoder, so the Java app can read hashes written here.
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(10, prefix=b"2a")).decode()


def check_password(pw: str, h: str | None) -> bool:
    return bool(h) and bcrypt.checkpw(pw.encode(), h.encode())


def _signer():
    return TimestampSigner(config.ENC_KEY or "dev", salt="remember")


def _fingerprint(user):
    return hashlib.sha256((user["password_hash"] or "").encode()).hexdigest()[:16]


def remember_value(user):
    # Tied to the password hash, so changing the password logs out every device.
    return _signer().sign(f"{user['id']}:{_fingerprint(user)}").decode()


USER_SQL = "SELECT id, email, password_hash, role, name, active, email_verified_at IS NOT NULL verified, hidden_tabs FROM users WHERE "


def current_user(request: Request):
    """The logged-in user (dict) or None. Deactivation takes effect on the next request, not the next login."""
    if hasattr(request.state, "me"):
        return request.state.me
    me = None
    uid = request.session.get("uid")
    if uid:
        me = db.row(USER_SQL + "id=%s", uid)
    elif request.cookies.get(REMEMBER):
        try:
            rid, fp = _signer().unsign(request.cookies[REMEMBER], max_age=REMEMBER_AGE).decode().split(":")
            u = db.row(USER_SQL + "id=%s", int(rid))
            if u and fp == _fingerprint(u) and u["active"] and u["password_hash"]:
                me, request.session["uid"] = u, u["id"]
        except (BadSignature, ValueError):
            pass
    if me and not (me["active"] and me["password_hash"]):
        request.session.clear()
        raise HTTPException(401, {"redirect": "/login?disabled"})
    if me:
        me["admin"] = me["role"] == "admin"
    request.state.me = me
    return me


def me_or_none(request: Request):
    return current_user(request)


def me(request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, {"redirect": "/login"})
    return u


def student(request: Request):
    u = me(request)
    if u["role"] != "student":
        raise HTTPException(403, "You don't have access to this section.")
    return u


# ---------- permissions (Perms.java) ----------

def level(u, module):
    if not u:
        return "none"
    if u["admin"]:
        return "edit"
    return db.val("SELECT level FROM permissions WHERE user_id=%s AND module=%s", u["id"], module) or "none"


def levels(user_id, admin):
    found = {} if admin else {r["module"]: r["level"] for r in db.rows("SELECT module, level FROM permissions WHERE user_id=%s", user_id)}
    return {m: "edit" if admin else found.get(m, "none") for m in MODULES}


def can(u, module, edit=False):
    """module "*" = any active staff user; "users" = admin only (never grantable)."""
    if not u:
        return False
    if u["admin"]:
        return True
    if module in ("users", "admin"):
        return False
    if module == "*":
        return True
    lv = level(u, module)
    return lv == "edit" if edit else lv != "none"


def need(module, edit=False):
    def check(request: Request):
        u = me(request)
        if u["role"] == "student" or not can(u, module, edit):
            raise HTTPException(403, "You don't have access to this section.")
        request.state.perm = module
        return u
    return check


class AdminRouter(APIRouter):
    """Every /admin handler states its permission; there is no way to add one without it, so a forgotten one fails closed.
    Usage: @r.get("/students", "students")  @r.post("/students/{id}", "students", edit=True)"""

    def get(self, path, module, edit=False, **kw):
        return self.api_route(path, methods=["GET"], dependencies=[Depends(need(module, edit))], **kw)

    def post(self, path, module, edit=True, **kw):
        return self.api_route(path, methods=["POST"], dependencies=[Depends(need(module, edit))], **kw)


# ---------- rate limits (Security.Guard) ----------
# ponytail: in-memory limiter, fine for one server; move counts to the DB if we ever run two.
_hits = defaultdict(deque)
_lock = Lock()
LIMITS = {"/api/enquire": ("enq", 5, 3600), "/api/signup": ("signup", 5, 3600), "/api/forgot-password": ("forgot", 5, 3600),
          "/api/login": ("login", 10, 900), "/api/verify-email": ("verify", 10, 900), "/api/t": ("t", 600, 3600),
          "/api/app/wins": ("wins", 20, 3600)}


def too_many(key, max_hits, window):
    now = time.time()
    with _lock:
        q = _hits[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= max_hits:
            return True
        q.append(now)
        return False


def forget_last(key):
    with _lock:
        if _hits.get(key):
            _hits[key].pop()


NOINDEX = ("/app", "/admin", "/login", "/signup", "/forgot-password", "/set-password", "/verify-email", "/notifications", "/connect")


