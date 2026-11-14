"""The post workflow from the brief (Posts.java):
draft → pending_approval → approved → scheduled → published, with changes_requested and failed branches."""
import threading
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from . import activity, config, db, mailer, publishing, publora
from .publishing import ym
from .web import Problem

NEXT = {
    "draft": {"pending_approval"},
    "pending_approval": {"approved", "changes_requested"},
    "changes_requested": {"pending_approval", "approved"},  # students may approve while we're editing
    "approved": {"scheduled", "failed"},
    "scheduled": {"published", "failed"},
    "failed": {"scheduled", "failed", "pending_approval"},  # pending: staff changed the text after a failure
    "published": set(),
}

# Staff may edit text, image and date only before approval, or after a Publora failure.
EDITABLE = {"draft", "pending_approval", "changes_requested", "failed"}

IST = ZoneInfo("Asia/Kolkata")  # the Java app's default zone


class NotFound(HTTPException):
    """404 (Java's Posts.NotFound)."""

    def __init__(self):
        super().__init__(404, "Not found")


def get(id):
    p = db.row("SELECT p.*, u.name student_name FROM posts p JOIN users u ON u.id=p.student_id WHERE p.id=%s", id)
    if p is None:
        raise NotFound()
    return p


def save(id, student_id, title, body, at, image_path, editor):
    """Creates or edits a post. Returns its id. An edit after changes_requested goes back to the student."""
    with db.tx():
        if id is None:
            new_id = db.run("INSERT INTO posts (student_id, title, body, scheduled_at, image_path, created_by) VALUES (%s,%s,%s,%s,%s,%s)",
                            student_id, title, body, at, image_path, editor)
            _version(new_id, body, editor)
            return new_id
        p = get(id)
        status = p["status"]
        if status not in EDITABLE:
            raise Problem(f"A post that is {status} can't be edited.")
        db.run("UPDATE posts SET title=%s, body=%s, scheduled_at=%s, image_path=COALESCE(%s, image_path) WHERE id=%s",
               title, body, at, image_path, id)
        changed = body != p["body"]
        if changed:
            _version(id, body, editor)
        # Back to the student after feedback; a changed pending post restarts their reply window.
        if status == "changes_requested" or (status == "pending_approval" and (changed or at != p["scheduled_at"])):
            send_for_approval(id, editor)
        # They approved other words: new text or image after a failure needs their approval again. A new date alone doesn't.
        if status == "failed" and (changed or image_path is not None):
            db.run("UPDATE posts SET approved_at=NULL, approved_via=NULL WHERE id=%s", id)
            send_for_approval(id, editor)
        return id


def send_for_approval(id, actor):
    """Sends a post to the student. They get at least auto_approve_hours to reply; if they neither approve nor
    leave remarks by auto_approve_at, it is approved automatically and goes out as scheduled."""
    _send_for_approval(id, actor, True)


def _send_for_approval(id, actor, auto_allowed):
    p = get(id)
    hours = auto_approve_hours()
    now = datetime.now().replace(microsecond=0)  # MySQL rounds fractions; whole seconds keep comparisons exact
    at = p["scheduled_at"]
    if at is None:
        raise Problem("Set a scheduled date before sending.")
    auto_at = _later(now + timedelta(hours=hours), at - timedelta(hours=hours))
    # Claude's rewrites (auto_allowed=False) only go out on the student's own tap, so they don't need the full window;
    # refusing them would leave the post stuck and re-run Claude on it every 5 minutes.
    if auto_allowed and auto_at > at - timedelta(minutes=10):
        raise Problem(f"The student needs {hours} hours to reply. Schedule this post for "
                      f"{nice(now + timedelta(hours=hours, minutes=10))} or later.")
    auto = auto_allowed and bool(db.val("SELECT auto_approve FROM students WHERE user_id=%s", p["student_id"]))
    if p["status"] != "pending_approval":
        _move(p, "pending_approval")
    db.run("UPDATE posts SET sent_at=%s, auto_approve_at=%s WHERE id=%s", now, auto_at if auto else None, id)
    mailer.notify(p["student_id"], "approval", f"New post to approve: {p['title']}"
                  + (f". It goes out automatically if you don't reply by {nice(auto_at)}." if auto else "."), f"/app/posts/{id}")


def rewrite(id, body, editor):
    """Claude's rewrite after the student's remarks. It goes back with no auto-approve deadline: nobody on the team
    has read it, so only the student's own tap (or staff approving for them) sends it out."""
    with db.tx():
        p = get(id)
        if p["status"] != "changes_requested":
            raise Problem("Only posts with changes requested are rewritten.")
        db.run("UPDATE posts SET body=%s WHERE id=%s", body, id)
        _version(id, body, editor)
        _send_for_approval(id, editor, False)
        activity.log(None, p["student_id"], "rewrite", "posts", id, "rewritten by Claude from the student's remarks", None)


def rewrite_queue():
    """Posts waiting for a rewrite, with the student's remarks since it was last sent."""
    rows = db.rows("""
        SELECT p.id, p.title, p.body, p.sent_at, p.student_id, s.ref_code, u.name FROM posts p
        JOIN students s ON s.user_id=p.student_id JOIN users u ON u.id=p.student_id
        WHERE p.status='changes_requested' ORDER BY p.updated_at""")
    for r in rows:
        r["remarks"] = db.col("SELECT body FROM post_comments WHERE post_id=%s AND user_id=%s AND created_at >= %s ORDER BY id",
                              r["id"], r["student_id"], r["sent_at"])
    return rows


def approve(id, student_id):
    """Student approves: from pending, or even while we're still editing after their feedback."""
    _approve_as(_own(id, student_id), "student")


def approve_for_student(id, staff_id, how):
    """Staff records an approval the student gave elsewhere (call, WhatsApp). The note says how."""
    if how is None or not how.strip():
        raise Problem("Say how the student approved, e.g. \"WhatsApp, 3 Nov\".")
    p = get(id)
    _approve_as(p, "staff")
    comment(id, staff_id, "Approved on the student's behalf: " + how.strip())


def auto_approve_due():
    """Approves posts whose reply window closed with no remarks: still pending, and no student comment since it was sent.
    Returns how many went out. Posts over the plan limit are skipped and reported to admin."""
    due = db.col("""
        SELECT p.id FROM posts p WHERE p.status='pending_approval' AND p.auto_approve_at IS NOT NULL AND p.auto_approve_at <= %s
        AND NOT EXISTS (SELECT 1 FROM post_comments c WHERE c.post_id=p.id AND c.user_id=p.student_id AND c.created_at >= p.sent_at)""",
                 datetime.now())
    n = 0
    for id in due:
        p = get(id)
        try:
            _approve_as(p, "auto")
            n += 1
        except Problem as e:
            if get(id)["status"] != "pending_approval":
                continue  # the student acted at the same moment: nothing to report
            db.run("UPDATE posts SET auto_approve_at=NULL WHERE id=%s", id)  # don't retry every 15 minutes
            mailer.notify_admins("failed", f"Couldn't auto-approve: {p['title']}",
                                 f"Post \"{p['title']}\" for {p['student_name']} was not auto-approved: {e}", f"/admin/posts/{id}")
    return n


def _approve_as(p, via):
    """Checks the plan limit, records who approved, tells the team, then schedules."""
    student_id = p["student_id"]
    student = via == "student"
    at = p["scheduled_at"]
    month = ym(date.today() if at is None else at)[2]
    limit = posts_per_month(student_id)
    if limit == 0:
        raise Problem("Your plan isn't active. Contact us to renew." if student else "The student's plan isn't active.")
    if used_in(student_id, month) >= limit:
        who = "You've" if student else "The student has"
        raise Problem(f"{who} used all {limit} posts for {month}. This post can move to next month.")
    _move(p, "approved")
    db.run("UPDATE posts SET approved_at=%s, approved_via=%s, auto_approve_at=NULL WHERE id=%s", datetime.now(), via, p["id"])
    what = {"auto": "Auto-approved (no reply)", "staff": "Approved for the student"}.get(via, "Approved")
    _notify_team(p, f"{what}: {p['title']}")
    if via == "auto":
        activity.log(None, student_id, "autoApprove", "posts", p["id"], "no reply by the deadline", None)
        mailer.notify(student_id, "approved", f"We didn't hear back, so \"{p['title']}\" goes out as scheduled on "
                      f"{nice(at)}. Reply on the post if you want it stopped.", f"/app/posts/{p['id']}")
    schedule(p["id"])


def auto_approve_hours():
    v = db.val("SELECT v FROM settings WHERE k='auto_approve_hours'")
    return 24 if v is None else int(v)


def nice(t):
    """EEE d MMM, h:mm a"""
    return "-" if t is None else f"{t:%a} {t.day} {t:%b}, {t.hour % 12 or 12}:{t:%M} {t:%p}"


def _later(a, b):
    return a if a > b else b


def request_changes(id, student_id, feedback):
    if feedback is None or not feedback.strip():
        raise Problem("Tell us what to change.")
    with db.tx():
        p = _own(id, student_id)
        _move(p, "changes_requested")
        db.run("UPDATE posts SET auto_approve_at=NULL WHERE id=%s", id)
        comment(id, student_id, feedback.strip())
        _notify_team(p, f"Changes requested: {p['title']}")


# ponytail: in-memory, one server; a DB claim column if we ever run two. Stops a double-clicked Retry posting twice.
_scheduling = set()
_scheduling_lock = threading.Lock()


def schedule(id):
    """approved/failed → scheduled on the student's posting account. Checks the provider's monthly cap
    (after the plan limit, which approve() checked). On any error the post becomes failed; the reason is admin-only."""
    with _scheduling_lock:
        if id in _scheduling:
            return
        _scheduling.add(id)
    try:
        _schedule_now(id)
    finally:
        with _scheduling_lock:
            _scheduling.discard(id)


def _schedule_now(id):
    p = get(id)
    if p["status"] not in ("approved", "failed"):
        return  # already scheduled by a request that got here first
    student_id = p["student_id"]
    try:
        at = p["scheduled_at"]
        if at is None:
            raise RuntimeError("The post has no scheduled date.")
        if at < datetime.now() + timedelta(minutes=5):
            raise RuntimeError("The scheduled time has passed. Pick a new date and retry.")
        account = publishing.ready(student_id)
        publishing.check_quota(student_id, at)
        image = p["image_path"]
        # The provider fetches media itself, so only send it when our site is publicly reachable.
        media = config.BASE_URL + image if image is not None and config.BASE_URL.startswith("https://") else None
        group_id = publora.schedule(account, publishing.linkedin_id(student_id), p["body"], at.replace(tzinfo=IST), media)
        _move(p, "scheduled")
        db.run("UPDATE posts SET provider_post_id=%s, error=NULL WHERE id=%s", group_id, id)
    except Exception as e:
        fail(p, str(e))


def fail(p, error):
    if p["status"] != "failed":
        _move(p, "failed")
    db.run("UPDATE posts SET error=%s WHERE id=%s", error, p["id"])
    mailer.notify_admins("failed", f"Post failed: {p['title']}", f"Post \"{p['title']}\" for {p['student_name']} failed: {error}",
                         f"/admin/posts/{p['id']}")


def student_message(post_id, student_id, body):
    """A student's message. On a pending post it also holds auto-approval until the team responds."""
    p = _own(post_id, student_id)
    comment(post_id, student_id, body)
    held = p["status"] == "pending_approval"
    _notify_team(p, ("Message (post on hold): " if held else "Message: ") + p["title"])


def team_replied(post_id):
    """The team answered on a pending post: earlier student messages stop holding it, and the student gets a fresh reply
    window from now (no auto-approval at all if that window would run past the post's time, so it waits for their tap)."""
    p = get(post_id)
    if p["status"] != "pending_approval" or p["auto_approve_at"] is None:
        return
    now, at = datetime.now().replace(microsecond=0), p["scheduled_at"]
    auto_at = _later(now + timedelta(hours=auto_approve_hours()), at - timedelta(hours=auto_approve_hours()))
    db.run("UPDATE posts SET sent_at=%s, auto_approve_at=%s WHERE id=%s", now,
           None if auto_at > at - timedelta(minutes=10) else auto_at, post_id)


def comment(post_id, user_id, body):
    db.run("INSERT INTO post_comments (post_id, user_id, body, created_at) VALUES (%s,%s,%s,%s)",
           post_id, user_id, body, datetime.now().replace(microsecond=0))


def used_in(student_id, m):
    """Posts approved or further along (including approved ones that failed and await a retry), in the month they are
    scheduled for. That is what counts against the plan. m: see publishing.ym."""
    start, end, _ = ym(m)
    return db.val("""
        SELECT COUNT(*) FROM posts WHERE student_id=%s
        AND (status IN ('approved','scheduled','published') OR (status='failed' AND approved_at IS NOT NULL))
        AND scheduled_at >= %s AND scheduled_at < %s""", student_id, start, end)


def posts_per_month(student_id):
    """0 when the student has no active plan today."""
    v = db.val("""
        SELECT LEAST(15, pl.posts_per_month + s.extra_posts) FROM subscriptions s JOIN plans pl ON pl.id=s.plan_id
        WHERE s.student_id=%s AND s.status='active' AND %s BETWEEN s.starts_on AND s.ends_on
        ORDER BY s.ends_on DESC LIMIT 1""", student_id, date.today())
    return 0 if v is None else int(v)


def pending(posts):
    """What the calendar's summary line needs: how many of the month's posts haven't gone out, and how many wait on approval."""
    return {"total": len(posts), "pending": sum(p["status"] != "published" for p in posts),
            "approval": sum(p["status"] == "pending_approval" for p in posts)}


def calendar(ym_, posts):
    """Month grid for a calendar: weeks of days, each day with its posts. Weeks start on Monday. ym_: see publishing.ym."""
    first = ym(ym_)[0].date()
    last = ym(ym_)[1].date() - timedelta(days=1)
    by_day = {}
    for p in posts:
        if isinstance(p.get("scheduled_at"), datetime):
            by_day.setdefault(p["scheduled_at"].date(), []).append(p)
    weeks, d, today = [], first - timedelta(days=first.weekday()), date.today()
    while d <= last:
        week = []
        for _ in range(7):
            week.append({"date": d, "inMonth": (d.year, d.month) == (first.year, first.month), "today": d == today,
                         "posts": by_day.get(d, [])})
            d += timedelta(days=1)
        weeks.append(week)
    return weeks


def _own(id, student_id):
    p = get(id)
    if p["student_id"] != student_id:
        raise NotFound()
    return p


def _move(p, to):
    """Only from the status we read: if someone else moved it meanwhile (a double tap, the auto-approve job), this one stops."""
    frm = p["status"]
    if to not in NEXT[frm]:
        raise Problem(f"A post that is {frm.replace('_', ' ')} can't move to {to.replace('_', ' ')}.")
    n = db.run("UPDATE posts SET status=%s WHERE id=%s AND status=%s", to, p["id"], frm)
    if n == 0:
        raise Problem("This post was just updated by someone else. Refresh to see where it is now.")
    p["status"] = to


def _version(post_id, body, editor):
    db.run("INSERT INTO post_versions (post_id, body, edited_by) VALUES (%s,%s,%s)", post_id, body, editor)


def _notify_team(p, message):
    link = f"/admin/posts/{p['id']}"
    mailer.notify_admins("feedback", f"{message} ({p['student_name']})", None, link)
    staff = db.val("SELECT assigned_staff_id FROM students WHERE user_id=%s", p["student_id"])
    if staff is not None:
        mailer.notify(staff, "feedback", f"{message} ({p['student_name']})", link)
