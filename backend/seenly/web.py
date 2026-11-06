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


class Guard:
    """ASGI middleware: www → bare domain, noindex on private pages, rate limits, and the activity log for every
    successful POST (form fields with secrets stripped)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        host = headers.get(b"host", b"").decode()
        path, method = scope["path"], scope["method"]
        if host.startswith("www."):
            q = scope.get("query_string", b"").decode()
            loc = f"{scope['scheme']}://{host[4:]}{path}{'?' + q if q else ''}"
            await send({"type": "http.response.start", "status": 301, "headers": [(b"location", loc.encode())]})
            return await send({"type": "http.response.body", "body": b""})
        if method == "POST" and path in LIMITS:
            name, n, window = LIMITS[path]
            client = scope.get("client")
            if too_many(f"{name}:{client[0] if client else ''}", n, window):
                body = json.dumps({"error": "Too many attempts. Please try again later."}).encode()
                await send({"type": "http.response.start", "status": 429, "headers": [(b"content-type", b"application/json")]})
                return await send({"type": "http.response.body", "body": body})
        # Tee the request body (form posts are small) so the activity log can describe the fields.
        chunks, size = [], 0

        async def tee():
            nonlocal size
            msg = await receive()
            if msg["type"] == "http.request" and size < 65536:
                chunks.append(msg.get("body", b""))
                size += len(msg.get("body", b""))
            return msg

        status = 500

        async def send_wrap(msg):
            nonlocal status
            if msg["type"] == "http.response.start":
                status = msg["status"]
                if path.removeprefix("/api").startswith(NOINDEX):
                    msg["headers"] = list(msg.get("headers", [])) + [(b"x-robots-tag", b"noindex, nofollow")]
            await send(msg)

        await self.app(scope, tee if method == "POST" else receive, send_wrap)
        if method == "POST" and status < 400:
            self._log(scope, headers, b"".join(chunks))

    @staticmethod
    def _log(scope, headers, body):
        state = scope.get("state", {})
        u, endpoint = state.get("me"), scope.get("endpoint")
        if not u or state.get("failed") or endpoint is None or getattr(endpoint, "__name__", "") in activity.NOT_LOGGED \
                or getattr(endpoint, "no_log", False):
            return
        path = scope["path"].removeprefix("/api")
        params = {}
        if headers.get(b"content-type", b"").startswith(b"application/x-www-form-urlencoded"):
            params = parse_qs(body.decode(errors="replace"), keep_blank_values=True)
        # ponytail: multipart (file upload) posts log the action without their fields.
        raw_id = scope.get("path_params", {}).get("id")
        eid = int(raw_id) if raw_id and str(raw_id).isdigit() else None
        module = state.get("perm")
        entity = module or ("portal" if path.startswith("/app") else "account")
        sid = params.get("studentId", [None])[0]
        client = scope.get("client")
        try:
            activity.log(u["id"], student_of(u, path, eid, sid), endpoint.__name__, entity, eid, activity.describe(params),
                         client[0] if client else None)
        except Exception as e:  # the action already happened; a logging hiccup must not turn it into an error
            print("activity log failed:", e)


def student_of(u, uri, eid, student_param):
    """Which student an action is about, so it shows on that student's timeline."""
    if u["role"] == "student":
        return u["id"]
    if student_param and str(student_param).isdigit():
        return int(student_param)
    if eid is None:
        return None
    sql = ("SELECT user_id FROM students WHERE user_id=%s" if uri.startswith(("/admin/students/", "/admin/messages/"))
           else "SELECT student_id FROM posts WHERE id=%s" if uri.startswith("/admin/posts/")
           else "SELECT student_id FROM payments WHERE id=%s" if uri.startswith("/admin/payments/")
           else "SELECT student_id FROM enquiries WHERE id=%s" if uri.startswith("/admin/enquiries/")
           else "SELECT student_id FROM notes WHERE id=%s" if uri.startswith("/admin/notes/") else None)
    return db.val(sql, eid) if sql else None


def no_log(fn):
    """For POST handlers that log themselves (login) or change nothing."""
    fn.no_log = True
    return fn


# ---------- errors ----------

def install_errors(app):
    @app.exception_handler(Problem)
    async def problem(request: Request, e: Problem):
        request.state.failed = True
        return JSONResponse({"error": str(e)}, 400)

    @app.exception_handler(pymysql.err.IntegrityError)
    async def dup(request: Request, e):
        if e.args and e.args[0] == 1062:
            return JSONResponse({"error": "That email or phone number is already used by another account."}, 400)
        raise e

    @app.exception_handler(HTTPException)
    async def http(request: Request, e: HTTPException):
        body = e.detail if isinstance(e.detail, dict) else {"error": e.detail}
        return JSONResponse(body, e.status_code)
