"""AdminController, part B: plans, payments, posts, referrals, team (users), activity, settings.
Every handler carries its @Perm (AdminRouter). POST handler names are the Java method names (activity-log actions)."""
import datetime
import re
import uuid

from fastapi import File, Form, HTTPException, Request, UploadFile

from .. import activity, blobs, db, mailer, payments, plans, posts, publishing
from ..web import MODULES, AdminRouter, Problem, can, go, levels, me

r = AdminRouter()


# ---------- local helpers (AdminController's private ones) ----------

def blank(s):
    return None if s is None or not s.strip() else s.strip()


def nz(s):
    return "" if s is None else s


def opt_int(s):
    """Spring binds an empty/missing optional number as null; FastAPI would 422 on ""."""
    s = blank(s)
    if s is None:
        return None
    try:
        return int(s)
    except ValueError:
        raise Problem("Check the numbers.")


def opt_date(s):
    s = blank(s)
    return None if s is None else datetime.date.fromisoformat(s)


def month(m):
    """PortalController.month (copied: portal.py pulls in many services). ?m=2026-11, anything else this month; first day of it."""
    if m and re.fullmatch(r"\d{4}-\d{2}", m) and 1 <= int(m[5:]) <= 12:
        return datetime.date(int(m[:4]), int(m[5:]), 1)
    return datetime.date.today().replace(day=1)


def active_students():
    return db.rows("SELECT u.id, u.name FROM users u JOIN students s ON s.user_id=u.id WHERE s.cancelled_on IS NULL ORDER BY u.name")


def ideas_for(student_id, model):
    """The client's goal, and post ideas for when they have no fresh work to share."""
    from .portal import GOALS, IDEAS, answers  # lazy: portal.py imports most services
    a = answers(db.val("SELECT onboarding_json FROM students WHERE user_id=%s", student_id))
    goal = a.get("goal_type") or ""
    model["goal"] = blank(a.get("goal_other")) if goal == "other" else GOALS.get(goal)
    model["goalNotes"] = a.get("goals")
    model["conditions"] = blank(a.get("conditions"))
    model["ideas"] = IDEAS.get(goal, IDEAS[""])


# ---------- Plans ----------

@r.get("/plans", "plans")
def plans_page():
    return dict(rows=plans.enrich_all(db.rows("""
        SELECT p.*, (SELECT COUNT(DISTINCT s.student_id) FROM subscriptions s WHERE s.plan_id=p.id) taken
        FROM plans p ORDER BY p.sort_order, p.id""")))


@r.post("/plans", "plans", edit=True)
def savePlan(id: str = Form(None), name: str = Form(""), postsPerMonth: int = Form(...), price: int = Form(...),
             months: int = Form(...), blurb: str = Form(None), sortOrder: str = Form(None), active: bool = Form(False),
             regularPrice: str = Form(None), offerLabel: str = Form(None), offerEndsOn: str = Form(None),
             seatsTotal: str = Form(None), featured: bool = Form(False)):
    pid, regular, seats = opt_int(id), opt_int(regularPrice), opt_int(seatsTotal)
    sort_order = opt_int(sortOrder) or 0
    if regular is not None and regular <= price:
        regular = None  # a "was" price only if it's really higher
    if seats is not None and seats < 1:
        seats = None
    if not name.strip() or postsPerMonth < 1 or postsPerMonth > 15 or price < 0 or months < 1:
        raise Problem("Plans need a name, 1–15 posts a month, a price and at least 1 month.")
    if pid is None:
        pid = db.run("INSERT INTO plans (name, posts_per_month, price, months, blurb, sort_order, active) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                     name.strip(), postsPerMonth, price, months, blank(blurb), sort_order, active)
    else:
        db.run("UPDATE plans SET name=%s, posts_per_month=%s, price=%s, months=%s, blurb=%s, sort_order=%s, active=%s WHERE id=%s",
               name.strip(), postsPerMonth, price, months, blank(blurb), sort_order, active, pid)
    db.run("UPDATE plans SET regular_price=%s, offer_label=%s, offer_ends_on=%s, seats_total=%s, featured=%s WHERE id=%s",
           regular, blank(offerLabel), opt_date(offerEndsOn), seats, featured, pid)
    return go("/admin/plans", ok="Plan saved. The website shows the change right away.")


# ---------- Payments ----------

@r.get("/payments", "payments")
def payments_page(student: str = None):
    student = opt_int(student)
    out = dict(
        rows=db.rows("""
            SELECT p.*, u.name student, r.name recorded FROM payments p JOIN users u ON u.id=p.student_id
            LEFT JOIN users r ON r.id=p.recorded_by WHERE (%s IS NULL OR p.student_id=%s) ORDER BY p.paid_on DESC, p.id DESC LIMIT 500""",
                     student, student),
        students=db.rows("SELECT u.id, u.name, s.ref_code FROM users u JOIN students s ON s.user_id=u.id WHERE s.cancelled_on IS NULL ORDER BY u.name"),
        allPlans=plans.active(), student=student, today=datetime.date.today(), formToken=str(uuid.uuid4()),
        addonPosts=payments.addon_posts(), addonPrice=payments.addon_price())
    if student is not None:
        out["credit"] = payments.credit_due(student)
        out["discount"] = payments.discount_for(student)
    return out


@r.post("/payments", "payments", edit=True)
def recordPayment(request: Request, studentId: int = Form(...), planId: int = Form(...), amount: int = Form(...),
                  method: str = Form(""), paidOn: datetime.date = Form(...), months: int = Form(...),
                  reference: str = Form(None), useCredit: bool = Form(False), addon: bool = Form(False),
                  formToken: str = Form(None)):
    if formToken is not None and not re.fullmatch(r"[0-9a-f-]{36}", formToken):
        formToken = None
    payments.record(studentId, planId, amount, method, paidOn, months, blank(reference), useCredit, addon, me(request)["id"], formToken)
    return go(f"/admin/payments?student={studentId}", ok="Payment recorded and plan updated.")


@r.post("/payments/{id}/refund", "payments", edit=True)
def refund(id: int, student: str = Form(None)):
    student = opt_int(student)
    payments.refund(id)
    return go("/admin/payments" + (f"?student={student}" if student is not None else ""),
              ok="Marked refunded. It no longer counts toward referral rewards.")


@r.post("/payments/{id}/edit", "payments", edit=True)
def editPayment(id: int, amount: int = Form(...), method: str = Form(""), paidOn: datetime.date = Form(...),
                reference: str = Form(None), student: str = Form(None)):
    student = opt_int(student)
    payments.update(id, amount, method, paidOn, blank(reference))
    return go("/admin/payments" + (f"?student={student}" if student is not None else ""), ok="Payment updated.")


# ---------- Posts ----------

@r.get("/posts", "posts")
def posts_page(m: str = None, student: str = None, status: str = None):
    ym = month(m)
    nxt = (ym + datetime.timedelta(days=32)).replace(day=1)
    sid, st = opt_int(student), blank(status)
    month_rows = db.rows("""
        SELECT p.id, p.title, p.status, p.scheduled_at, u.name student_name FROM posts p JOIN users u ON u.id=p.student_id
        WHERE p.scheduled_at >= %s AND p.scheduled_at < %s AND (%s IS NULL OR p.student_id=%s) AND (%s IS NULL OR p.status=%s)
        ORDER BY p.scheduled_at""", ym, nxt, sid, sid, st, st)
    return dict(
        weeks=posts.calendar(ym, month_rows), pending=posts.pending(month_rows),
        list=db.rows("""
            SELECT p.id, p.title, p.status, p.scheduled_at, p.updated_at, u.name student_name FROM posts p JOIN users u ON u.id=p.student_id
            WHERE (%s IS NULL OR p.student_id=%s) AND (%s IS NULL OR p.status=%s) ORDER BY p.updated_at DESC LIMIT 200""", sid, sid, st, st),
        month=ym.strftime("%Y-%m"), students=active_students(),
        f=dict(student="" if sid is None else str(sid), status=nz(status)))


@r.get("/posts/new", "posts", edit=True)
def newPost(student: str = None):
    sid = opt_int(student)
    t = db.val("SELECT v FROM settings WHERE k='default_post_time'") or "10:00"
    post = {k: None for k in ("id", "image_path", "provider_post_id", "error", "student_name", "approved_at", "approved_via", "auto_approve_at")}
    post.update(student_id=sid or 0, title="", body="", status="draft",
                scheduled_at=datetime.datetime.combine(datetime.date.today() + datetime.timedelta(days=3), datetime.time.fromisoformat(t)))
    model = dict(post=post, students=active_students(), editable=True)
    if sid is not None:
        ideas_for(sid, model)
    return model


@r.get("/posts/{id}", "posts")
def post_page(id: int, request: Request):
    p = posts.get(id)
    model = dict(
        post=p, editable=p["status"] in posts.EDITABLE and can(me(request), "posts", True), students=active_students(),
        versions=db.rows("SELECT v.body, v.created_at, u.name FROM post_versions v LEFT JOIN users u ON u.id=v.edited_by WHERE v.post_id=%s ORDER BY v.id DESC", id),
        comments=db.rows("SELECT c.body, c.created_at, u.name, u.role FROM post_comments c JOIN users u ON u.id=c.user_id WHERE c.post_id=%s ORDER BY c.id", id))
    ideas_for(p["student_id"], model)
    return model


def save_image(image):
    """Stores a PNG/JPEG/WebP under a random name and returns its public path, or None when nothing was uploaded."""
    if image is None or not image.filename:
        return None
    ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(image.content_type)
    if not ext:
        raise Problem("Images must be PNG, JPEG or WebP.")
    name = f"{uuid.uuid4()}{ext}"
    blobs.put(name, image.content_type, True, image)
    return "/uploads/" + name


@r.post("/posts", "posts", edit=True)
def savePost(request: Request, id: str = Form(None), studentId: int = Form(...), title: str = Form(""), body: str = Form(""),
             scheduledAt: datetime.datetime = Form(...), image: UploadFile = File(None), action: str = Form("save")):
    if not title.strip() or len(title) > 150:
        raise Problem("Title is required (150 characters max).")
    if not body.strip() or len(body) > 3000:
        raise Problem("Post text is required and LinkedIn allows 3000 characters max.")
    if not db.val("SELECT COUNT(*) FROM students WHERE user_id=%s", studentId):
        raise Problem("Pick a client for this post.")
    uid = me(request)["id"]
    post_id = posts.save(opt_int(id), studentId, title.strip(), body.strip(), scheduledAt, save_image(image), uid)
    if action == "send" and posts.get(post_id)["status"] == "draft":
        try:
            posts.send_for_approval(post_id, uid)
        except Problem as e:
            # Saved, not sent: land on the saved draft, so trying again edits it instead of making a second one.
            return go(f"/admin/posts/{post_id}", error=f"Saved as a draft, not sent: {e}")
    return go(f"/admin/posts/{post_id}", ok="Saved and sent to the student." if action == "send" else "Saved.")


@r.post("/posts/{id}/send", "posts", edit=True)
def send(id: int, request: Request):
    posts.send_for_approval(id, me(request)["id"])
    return go(f"/admin/posts/{id}", ok="Sent to the student for approval.")


@r.post("/posts/{id}/retry", "posts", edit=True)
def retry(id: int):
    if posts.get(id)["status"] != "failed":
        raise Problem("Only failed posts can be retried.")
    posts.schedule(id)
    p = posts.get(id)
    if p["status"] == "scheduled":
        return go(f"/admin/posts/{id}", ok="Scheduled.")
    return go(f"/admin/posts/{id}", error=f"Still failing: {p['error']}")


@r.post("/posts/{id}/approve", "posts", edit=True)
def approveForStudent(id: int, request: Request, how: str = Form("")):
    posts.approve_for_student(id, me(request)["id"], how)
    p = posts.get(id)
    if p["status"] == "scheduled":
        return go(f"/admin/posts/{id}", ok="Approved and scheduled.")
    return go(f"/admin/posts/{id}", error=f"Approved, but scheduling failed: {p['error']}")


@r.post("/posts/{id}/comment", "posts", edit=True)
def comment(id: int, request: Request, body: str = Form("")):
    if not body.strip() or len(body) > 2000:
        raise Problem("Comment can't be empty or over 2000 characters.")
    p = posts.get(id)
    posts.comment(id, me(request)["id"], body.strip())
    posts.team_replied(id)
    if p["status"] != "draft":
        mailer.notify(p["student_id"], "comment", f"New comment on: {p['title']}", f"/app/posts/{id}")
    # ponytail: Java went to #comments; same-path redirect reloads in place, the thread is at the bottom of the page
    return go(f"/admin/posts/{id}")


@r.post("/posts/{id}/delete", "posts", edit=True)
def deletePost(id: int):
    if db.run("DELETE FROM posts WHERE id=%s AND status='draft'", id) == 0:
        raise Problem("Only drafts can be deleted.")
    return go("/admin/posts", ok="Draft deleted.")


# ---------- Referrals ----------

@r.get("/referrals", "referrals")
def referrals():
    return dict(rows=db.rows("""
        SELECT rr.*, a.name referrer, b.name referred FROM referral_rewards rr
        JOIN users a ON a.id=rr.referrer_id JOIN users b ON b.id=rr.referred_id
        ORDER BY rr.given_on IS NOT NULL, rr.due_on DESC"""))


@r.post("/referrals/{id}/given", "referrals", edit=True)
def markGiven(id: int):
    db.run("UPDATE referral_rewards SET given_on=%s WHERE id=%s AND given_on IS NULL", datetime.date.today(), id)
    return go("/admin/referrals", ok="Marked as given.")


# ---------- Users and permissions (admin only) ----------

@r.get("/users", "users")
def users():
    return dict(rows=db.rows("""
        SELECT id, name, email, phone, role, active, password_hash IS NOT NULL has_login FROM users
        WHERE role IN ('admin','staff') ORDER BY role, name"""))


@r.post("/users", "users", edit=False)
def createStaff(name: str = Form(""), email: str = Form(""), phone: str = Form(None)):
    if not name.strip() or "@" not in email:
        raise Problem("Name and email are required.")
    digits = re.sub(r"\D", "", phone or "")
    with db.tx():
        uid = db.run("INSERT INTO users (name, email, phone, role) VALUES (%s,%s,%s,'staff')",
                     name.strip(), email.strip().lower(), digits or None)
        for m in MODULES:
            db.run("INSERT INTO permissions (user_id, module, level) VALUES (%s,%s,'none')", uid, m)
        mailer.invite(uid)
    return go(f"/admin/users/{uid}")


@r.get("/users/{id}", "users")
def user(id: int):
    u = db.row("SELECT id, name, email, phone, role, active FROM users WHERE id=%s AND role IN ('admin','staff')", id)
    if not u:
        raise HTTPException(404, "Not found")
    return dict(u=u, levels=[dict(module=m, level=lv) for m, lv in levels(id, False).items()])


@r.post("/users/{id}/perms", "users", edit=False)
async def savePerms(id: int, request: Request):
    # ponytail: async only to read the whole form (Java's @RequestParam Map); the DB calls are a handful of quick writes.
    form = await request.form()
    with db.tx():
        for m in MODULES:
            lv = form.get("perm_" + m, "none")
            if lv not in ("none", "view", "edit"):
                raise Problem("Bad level for " + m)
            db.run("INSERT INTO permissions (user_id, module, level) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE level=VALUES(level)", id, m, lv)
    return go(f"/admin/users/{id}", ok="Permissions saved. They apply on the user's next click.")


@r.post("/users/{id}/active", "users", edit=False)
def toggleActive(id: int, request: Request):
    if id == me(request)["id"]:
        raise Problem("You can't deactivate yourself.")
    db.run("UPDATE users SET active=NOT active WHERE id=%s AND role='staff'", id)
    return go(f"/admin/users/{id}", ok="Updated.")


@r.post("/users/{id}/invite", "users", edit=False)
def inviteStaff(id: int):
    mailer.invite(id)
    return go(f"/admin/users/{id}", ok="Invite sent.")


@r.get("/audit", "users")
def audit(user: str = None):
    return dict(rows=activity.recent(opt_int(user)))


# ---------- Settings ----------

@r.get("/settings", "*")
def settings(request: Request):
    """Everyone on the team can open Settings for their own menu; the shared settings need the settings permission."""
    if not can(me(request), "settings", False):
        return dict(settings=None)
    return dict(settings=db.rows("SELECT k, v FROM settings WHERE k NOT LIKE 'vapid%%' ORDER BY k"),
                mail=mailer.on(), workspace=publishing.workspace())


@r.post("/settings", "settings", edit=True)
def saveSettings(admin_email: str = Form(""), posting_inbox: str = Form(""), default_post_time: str = Form(""),
                 auto_approve_hours: int = Form(...), addon_posts: int = Form(...), addon_price: int = Form(...)):
    if addon_posts < 1 or addon_posts > 10 or addon_price < 0:
        raise Problem("Add-on must be 1 to 10 posts and a price of ₹0 or more.")
    if auto_approve_hours < 1 or auto_approve_hours > 168:
        raise Problem("Reply window must be 1 to 168 hours.")
    if admin_email.strip() and "@" not in admin_email:
        raise Problem("Admin email looks wrong.")
    if "@" not in posting_inbox:
        raise Problem("Posting inbox must be an email address.")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", default_post_time):
        raise Problem("Default time must be HH:MM.")
    for k, v in dict(admin_email=admin_email.strip(), posting_inbox=posting_inbox.strip(), default_post_time=default_post_time,
                     auto_approve_hours=str(auto_approve_hours), addon_posts=str(addon_posts), addon_price=str(addon_price)).items():
        db.run("INSERT INTO settings (k, v) VALUES (%s,%s) ON DUPLICATE KEY UPDATE v=VALUES(v)", k, v)
    return go("/admin/settings", ok="Settings saved.")


@r.post("/settings/menu", "*", edit=False)
def saveMenu(request: Request, hide: list[str] = Form([])):
    keys = ",".join(k for k in hide if re.fullmatch(r"[a-z]{1,20}", k))
    db.run("UPDATE users SET hidden_tabs=%s WHERE id=%s", keys, me(request)["id"])
    return go("/admin/settings", ok="Menu saved.")
