"""An MCP server for the founder's own Claude, on any laptop (McpController.java): claude mcp add --transport http seenly
https://<site>/mcp --header "Authorization: Bearer $SEENLY_BOT_TOKEN". Off (404) unless SEENLY_BOT_TOKEN is set.
Each call runs as the first active admin, and writes go through the admin route handlers, so they get the same checks,
history and notifications as the admin pages. Read only: activity, reviews, payments, enquiries.
ponytail: stateless JSON-RPC over POST, no SSE or sessions; move to the MCP SDK if tools need streaming.
"""
import datetime
import importlib
import inspect
import json
import re
import typing

import pymysql
from fastapi import APIRouter, Body, Header, HTTPException, Request, params
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from pydantic.fields import FieldInfo

from .. import activity, db, messages, posts
from ..web import USER_SQL, Problem
from .bot import check

r = APIRouter()

TOOLS = {}


def tool(name, description, action, required, props, run):
    """action: for tools that change something, the activity log's action name, as if posted from the admin pages."""
    TOOLS[name] = dict(name=name, description=description, inputSchema=dict(type="object", properties=props, required=required),
                       action=action, run=run)


def p(type_, description):
    return dict(type=type_, description=description)


def one_of(description, *values):
    return dict(type="string", description=description, enum=list(values))


CLIENT_ID = p("integer", "A client's id, from list_clients")


# ---------- argument helpers (same rules as the Java ones) ----------

def _s(v):
    return ("true" if v else "false") if isinstance(v, bool) else str(v)


def opt(a, k):
    return None if a.get(k) is None or not _s(a[k]).strip() else _s(a[k]).strip()


def s(a, k):
    return "" if a.get(k) is None else _s(a[k]).strip()


def orr(a, k, fallback):
    """The given field, or the fallback; a dict fallback means "what the row has now"."""
    if isinstance(fallback, dict):
        fallback = None if fallback.get(k) is None else str(fallback[k])
    return opt(a, k) if opt(a, k) is not None else fallback


def num(a, k):
    return 0 if opt(a, k) is None else int(opt(a, k))


def rid(redirect):
    """The id at the end of an admin page's redirect, e.g. /admin/posts/12 or /admin/students/7?new."""
    return int(re.sub(r"^.*/(\d+)\D*$", r"\1", redirect))


def client(cid):
    c = db.row("SELECT u.name, u.email, u.phone, u.active, u.created_at joined_at, s.* FROM users u JOIN students s ON s.user_id=u.id WHERE u.id=%s", cid)
    if not c:
        raise posts.NotFound()
    return c


def team_message(mid):
    row = db.row("SELECT from_client FROM messages WHERE id=%s", mid)
    if row is None:
        raise posts.NotFound()
    if row["from_client"]:
        raise Problem("That message is from the client: only the team's own messages can be changed.")


# ---------- calling the admin pages' handlers as the admin ----------

def _admin_attr(name):
    for mod in ("admin", "admin2"):
        try:
            m = importlib.import_module(f"{__package__}.{mod}")
        except ModuleNotFoundError:
            continue
        if hasattr(m, name):
            return getattr(m, name)
    raise AttributeError(f"admin route {name} isn't ported yet")


def _coerce(v, ann):
    types = typing.get_args(ann) or (ann,)
    if isinstance(v, str):
        if datetime.datetime in types:
            return datetime.datetime.fromisoformat(v)
        if datetime.date in types:
            return datetime.date.fromisoformat(v)
        if int in types and re.fullmatch(r"-?\d+", v):
            return int(v)
    elif v is not None and str in types:  # the handler parses the form string itself
        return v.strftime("%Y-%m-%dT%H:%M") if isinstance(v, datetime.datetime) else v.isoformat() if isinstance(v, datetime.date) else str(v)
    return v


def admin(handler, me, /, **kw):
    """Java's admin.someHandler(...): calls the handler with the Java @RequestParam names; the logged-in user, the
    request and any form field not given are filled in. Returns the go() dict ({redirect, ok?, error?})."""
    fn = _admin_attr(handler)
    fake = Request({"type": "http", "method": "POST", "path": "/mcp", "headers": [], "query_string": b"", "client": None,
                    "state": {"me": me}, "session": {}})
    args = {}
    for prm in inspect.signature(fn, eval_str=True).parameters.values():
        if prm.name in kw:
            args[prm.name] = _coerce(kw[prm.name], prm.annotation)
        elif prm.annotation is Request:
            args[prm.name] = fake
        elif isinstance(prm.default, params.Depends):
            args[prm.name] = me
        elif isinstance(prm.default, FieldInfo):
            args[prm.name] = None if prm.default.is_required() else prm.default.get_default(call_default_factory=True)
    out = fn(**args)
    if isinstance(out, Response):
        out = json.loads(out.body or b"{}")
    return out or {}


def quiet():
    return _admin_attr("QUIET")


# ---------- the tools ----------

def _list_clients(a, me):
    q = "%" + s(a, "query") + "%"
    return db.rows("""
        SELECT u.id, u.name, u.email, u.phone, s.segment, s.college, s.company, s.linkedin_status, s.cancelled_on, u.created_at
        FROM users u JOIN students s ON s.user_id=u.id
        WHERE u.name LIKE %s OR u.email LIKE %s OR u.phone LIKE %s ORDER BY u.name LIMIT 200""", q, q, q)


def _get_client(a, me):
    c = {k: v for k, v in client(num(a, "client_id")).items()
         if k not in ("linkedin_password_enc", "resume_text", "resume_path", "setup_json", "visitor")}
    c["plans"] = db.rows("SELECT x.*, pl.name plan FROM subscriptions x JOIN plans pl ON pl.id=x.plan_id WHERE x.student_id=%s ORDER BY x.starts_on DESC",
                         num(a, "client_id"))
    c["posts"] = db.rows("SELECT id, title, status, scheduled_at FROM posts WHERE student_id=%s ORDER BY scheduled_at DESC LIMIT 20", num(a, "client_id"))
    return c


def _create_client(a, me):
    res = admin("createStudent", me, name=s(a, "name"), email=s(a, "email"), phone=s(a, "phone"), college=opt(a, "college"),
                year=opt(a, "year"), branch=opt(a, "branch"), referralCode=opt(a, "referral_code"), segment=orr(a, "segment", "student"),
                company=opt(a, "company"), jobTitle=opt(a, "job_title"), experience=None, linkedinStatus="has_account")
    return dict(client_id=rid(res["redirect"]))


def _update_client(a, me):
    cid = num(a, "client_id")
    c = client(cid)
    dob = orr(a, "dob", None if c.get("dob") is None else str(c["dob"]))
    admin("updateStudent", me, id=cid, name=orr(a, "name", c), email=orr(a, "email", c), phone=orr(a, "phone", c),
          college=orr(a, "college", c), year=orr(a, "year", c), branch=orr(a, "branch", c), linkedinUrl=orr(a, "linkedin_url", c),
          assignedStaffId=c.get("assigned_staff_id"), segment=orr(a, "segment", c), company=orr(a, "company", c),
          jobTitle=orr(a, "job_title", c), experience=orr(a, "experience", c),
          dob=None if dob is None else datetime.date.fromisoformat(dob), linkedinStatus=orr(a, "linkedin_status", c),
          linkedinEmail="" if c.get("linkedin_email") is None else str(c["linkedin_email"]), linkedinPassword="")
    return dict(ok=True)


def _cancel_client(a, me):
    client(num(a, "client_id"))
    return dict(message=admin("cancel", me, id=num(a, "client_id")).get("ok"))


def _list_posts(a, me):
    return db.rows("""
        SELECT p.id, p.student_id AS client_id, u.name AS client, p.title, p.status, p.scheduled_at, p.error
        FROM posts p JOIN users u ON u.id=p.student_id
        WHERE (%s='' OR p.status=%s) AND (%s=0 OR p.student_id=%s)
        ORDER BY COALESCE(p.scheduled_at, p.updated_at) DESC LIMIT 100""", s(a, "status"), s(a, "status"), num(a, "client_id"), num(a, "client_id"))


def _get_post(a, me):
    pid = num(a, "post_id")
    post = dict(posts.get(pid))
    post["comments"] = db.rows("SELECT c.body, c.created_at, u.name, u.role FROM post_comments c JOIN users u ON u.id=c.user_id WHERE c.post_id=%s ORDER BY c.id", pid)
    post["versions"] = db.rows("SELECT v.body, v.created_at, u.name FROM post_versions v LEFT JOIN users u ON u.id=v.edited_by WHERE v.post_id=%s ORDER BY v.id DESC", pid)
    return post


def _save_post(a, me):
    pid = None if opt(a, "post_id") is None else num(a, "post_id")
    old = {} if pid is None else posts.get(pid)
    at = orr(a, "scheduled_at", None if old.get("scheduled_at") is None else old["scheduled_at"].isoformat())
    if at is None:
        raise Problem("Give scheduled_at, e.g. 2026-11-20T10:00.")
    student = num(a, "client_id") if pid is None else old["student_id"]
    res = admin("savePost", me, id=pid, studentId=student, title=orr(a, "title", old), body=orr(a, "body", old),
                scheduledAt=datetime.datetime.fromisoformat(at), image=None, action="send" if s(a, "send") == "true" else "save")
    saved = rid(res["redirect"])
    out = dict(post_id=saved, status=posts.get(saved)["status"])
    if res.get("error") is not None:
        out["warning"] = res["error"]
    return out


def _send_post(a, me):
    admin("send", me, id=num(a, "post_id"))
    return dict(status=posts.get(num(a, "post_id"))["status"])


def _delete_post(a, me):
    admin("deletePost", me, id=num(a, "post_id"))
    return dict(ok=True)


def _list_messages(a, me):
    if num(a, "client_id") > 0:
        return messages.open(num(a, "client_id"), False, False)
    return db.rows("""
        SELECT m.id, m.student_id AS client_id, u.name AS client, m.body, m.created_at
        FROM messages m JOIN users u ON u.id=m.student_id
        WHERE m.from_client AND m.read_at IS NULL ORDER BY m.id""")


def _send_message(a, me):
    admin("reply", me, id=num(a, "client_id"), body=s(a, "body"))
    return dict(ok=True)


def _edit_message(a, me):
    problem = messages.problem(s(a, "body"))
    if problem is not None:
        raise Problem(problem)
    team_message(num(a, "message_id"))
    db.run("UPDATE messages SET body=%s WHERE id=%s", s(a, "body"), num(a, "message_id"))
    return dict(ok=True)


def _delete_message(a, me):
    team_message(num(a, "message_id"))
    db.run("DELETE FROM messages WHERE id=%s", num(a, "message_id"))
    return dict(ok=True)


def _list_notes(a, me):
    return db.rows("""
        SELECT n.id, n.body, n.created_at, u.name author FROM notes n JOIN users u ON u.id=n.author_id
        WHERE n.student_id=%s OR n.enquiry_id IN (SELECT id FROM enquiries WHERE student_id=%s) ORDER BY n.created_at DESC""",
                   num(a, "client_id"), num(a, "client_id"))


def _add_note(a, me):
    client(num(a, "client_id"))
    admin("studentNote", me, id=num(a, "client_id"), body=s(a, "body"))
    return dict(ok=True)


