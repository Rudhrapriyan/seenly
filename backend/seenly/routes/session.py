"""Login, logout, and /api/session: what every page needs (Advice.common in the Java app)."""
import datetime

from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse

from .. import activity, config, db
from ..web import (REMEMBER, REMEMBER_AGE, USER_SQL, check_password, current_user, forget_last, go, ip, levels, no_log,
                   remember_value)

r = APIRouter()

# The client portal menu: full labels in the sidebar, short ones in the phone tab bar. also: another path that lights the tab up.
CLIENT_TABS = [
    dict(key="home", label="Home", shortLabel="Home", href="/app", also=None, icon="M3 10.5 12 3l9 7.5M5 9v12h14V9M10 21v-6h4v6"),
    dict(key="wins", label="My wins", shortLabel="Wins", href="/app/wins", also=None, icon="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"),
    dict(key="posts", label="My posts", shortLabel="Posts", href="/app/calendar", also="/app/posts", icon="M5 4h14a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM8 2v4M16 2v4M3 10h18"),
    dict(key="chat", label="Messages", shortLabel="Chat", href="/app/messages", also=None, icon="M21 12a8 8 0 0 1-11.6 7.1L4 21l1.9-5.4A8 8 0 1 1 21 12z"),
    dict(key="about", label="About me", shortLabel="About me", href="/app/onboarding", also=None, icon="M12 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8zM4 21c0-4 3.6-6 8-6s8 2 8 6"),
    dict(key="profile", label="Profile", shortLabel="Profile", href="/app/profile", also=None, icon="M4 7h10M18 7h2M4 17h4M12 17h8M16 5a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM10 15a2 2 0 1 1 0 4 2 2 0 0 1 0-4z"),
]

# The admin menu, in order. module: the permission that shows it; "admin" = admins only, "*" = everyone.
TABS = [
    ("today", "Today", "/admin", "Daily work", "*", "M3 10.5 12 3l9 7.5M5 9v12h14V9M10 21v-6h4v6"),
    ("enquiries", "Enquiries", "/admin/enquiries", "Daily work", "enquiries", "M22 12h-6l-2 3h-4l-2-3H2M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"),
    ("clients", "Clients", "/admin/students", "Daily work", "students", "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 3a4 4 0 1 1 0 8 4 4 0 0 1 0-8zM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"),
    ("messages", "Messages", "/admin/messages", "Daily work", "students", "M21 12a8 8 0 0 1-11.6 7.1L4 21l1.9-5.4A8 8 0 1 1 21 12z"),
    ("posts", "Posts", "/admin/posts", "Daily work", "posts", "M5 4h14a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM8 2v4M16 2v4M3 10h18"),
    ("payments", "Payments", "/admin/payments", "Money", "payments", "M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zM2 10h20M6 15h4"),
    ("plans", "Plans & offers", "/admin/plans", "Money", "plans", "M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8zM7.5 7.5h.01"),
    ("referrals", "Referrals", "/admin/referrals", "Money", "referrals", "M20 12v9H4v-9M2 7h20v5H2zM12 21V7M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7zM12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z"),
    ("reviews", "Reviews", "/admin/reviews", "Team", "admin", "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"),
    ("team", "Team", "/admin/users", "Team", "admin", "M12 3a4 4 0 1 1 0 8 4 4 0 0 1 0-8zM4 21c0-4 3.6-6 8-6s8 2 8 6"),
    ("activity", "Activity", "/admin/audit", "Team", "admin", "M22 12h-4l-3 9L9 3l-3 9H2"),
    ("settings", "Settings", "/admin/settings", "Team", "*", "M4 7h10M18 7h2M4 17h4M12 17h8M16 5a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM10 15a2 2 0 1 1 0 4 2 2 0 0 1 0-4z"),
]
# Today and Settings can't be tucked away: one is home, the other is where you bring tabs back.
ALWAYS_SHOWN = {"today", "settings"}


def menu(u, can_map):
    """menu: [{group, tabs}] shown; more: tabs this person tucked away; menuAll: every tab they may open (for Settings).
    The frontend marks the active tab from the current path."""
    hidden = set((u["hidden_tabs"] or "").split(","))
    groups, more, all_tabs = {}, [], []
    for key, lbl, href, group, module, icon in TABS:
        if not (module == "*" or (u["admin"] if module == "admin" else can_map.get(module) != "none")):
            continue
        tucked = key in hidden and key not in ALWAYS_SHOWN
        t = dict(key=key, label=lbl, href=href, icon=icon, hidden=tucked)
        all_tabs.append(t)
        (more if tucked else groups.setdefault(group, [])).append(t)
    return dict(menu=[dict(group=g, tabs=t) for g, t in groups.items()], more=more, menuAll=all_tabs)


@r.get("/session")
def session(request: Request):
    u = current_user(request)
    out = dict(baseUrl=config.BASE_URL, me=None)
    if not u:
        return out
    out["me"] = dict(id=u["id"], email=u["email"], name=u["name"], role=u["role"], admin=u["admin"])
    try:
        from .. import push
        out["vapidKey"] = push.public_key()
    except Exception:
        out["vapidKey"] = None
    out["unread"] = db.val("SELECT COUNT(*) FROM notifications WHERE user_id=%s AND read_at IS NULL", u["id"])
    if u["role"] == "student":
        out["clientTabs"] = CLIENT_TABS
    else:
        can_map = levels(u["id"], u["admin"])
        out["can"] = can_map
        if can_map["students"] != "none":
            out["chatDot"] = bool(db.val("SELECT EXISTS (SELECT 1 FROM messages WHERE from_client AND read_at IS NULL)"))
        out.update(menu(u, can_map))
    return out


@r.post("/login")
@no_log
def login(request: Request, email: str = Form(""), password: str = Form(""), remember: str = Form(None)):
    """Spring formLogin: bad credentials → ?error; right password but email unverified → fresh link + ?unverified."""
    email = email.strip().lower()
    u = db.row(USER_SQL + "email=%s", email)
    addr = ip(request)
    if not u or not check_password(password, u["password_hash"]) or not u["active"]:
        activity.log(u["id"] if u else None, None, "loginFailed", "account", u["id"] if u else None,
                     "email=" + activity.truncate(email, 150), addr)
        return JSONResponse({"redirect": "/login?error"}, 400)
    if not u["verified"]:
        from .. import mailer
        mailer.verify_email(u["id"])
        return JSONResponse({"redirect": "/login?unverified"}, 400)
    forget_last(f"login:{addr}")  # only failed attempts count toward the limit (shared college/office IPs)
    request.session.clear()
    request.session["uid"] = u["id"]
    db.run("UPDATE users SET last_login_at=%s, login_count=login_count+1 WHERE id=%s", datetime.datetime.now(), u["id"])
    activity.log(u["id"], u["id"] if u["role"] == "student" else None, "login", "account", u["id"], None, addr)
    res = JSONResponse(go("/app" if u["role"] == "student" else "/admin"))
    if remember:
        res.set_cookie(REMEMBER, remember_value(u), max_age=REMEMBER_AGE, httponly=True, samesite="lax",
                       secure=config.BASE_URL.startswith("https"))
    return res


@r.post("/logout")
@no_log
def logout(request: Request):
    request.session.clear()
    res = JSONResponse(go("/"))
    res.delete_cookie(REMEMBER)
    return res
