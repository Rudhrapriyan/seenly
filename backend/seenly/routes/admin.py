"""AdminController.java, part A: home, enquiries, students (and everything under a student), chat, scheduled and
birthday messages, reviews. Plans, payments, posts, referrals, users, audit and settings are in admin2.py.

Redirects back to the page the form is on drop the Java "#anchor": the React page reloads in place and keeps its
open section, and a hash-only change wouldn't reload the data."""
import datetime
import json
import re
from urllib.parse import quote

from fastapi import Depends, File, Form, UploadFile
from fastapi.responses import Response

from .. import activity, crypto, db, mailer, messages, payments, publishing, resumes, visits, wins
from .. import config
from ..posts import NotFound
from ..web import AdminRouter, Problem, can, go, me

r = AdminRouter()

# ---------- helpers (local copies of PortalController statics and AdminController privates) ----------

# Profile setup for clients new to LinkedIn: [key, label].
SETUP_STEPS = [
    ["account", "Account created by the client on their own phone"],
    ["photo", "Profile photo and banner"],
    ["headline", "Headline"],
    ["about", "About section"],
    ["experience", "Experience and education"],
    ["skills", "Skills"],
    ["connected", "LinkedIn connected for posting"],
]
ONBOARDING_FIELDS = ["projects", "internships", "achievements", "skills", "tone", "avoid", "goals", "headline",
                     "goal_type", "goal_other", "conditions"]
GOALS = [["internship", "Land an internship"], ["placement", "Get placed"], ["first_job", "Land my first job"],
         ["switch", "Switch jobs"], ["promotion", "Grow in my current role"], ["clients", "Win clients or freelance work"],
         ["name", "Build a name in my field"], ["other", "Other"]]

# Left out of a client's activity log: routine, or already visible elsewhere (chat, notes, the field histories).
QUIET = {"login", "readAll", "sendMessage", "reply", "markUnread", "studentNote", "deleteNote",
         "deleteChange", "clearChanges", "subscribePush", "removePush", "testPush"}
LOG_PAGE = 50
ENQUIRY_STATUSES = ["new", "contacted", "converted", "lost"]


def blank(s):
    return None if s is None or not str(s).strip() else str(s).strip()


def to_int(s):
    """Java's optional Long param: blank → None."""
    s = blank(s)
    if s is None:
        return None
    try:
        return int(s)
    except ValueError:
        raise Problem("Not a number: " + s)


def to_date(s):
    s = blank(s)
    if s is None:
        return None
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        raise Problem("Not a date: " + s)


def _json_map(text):
    if text is None:
        return {}
    try:
        v = json.loads(text)
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


answers = setup_done = _json_map


def days_since(at):
    if isinstance(at, datetime.datetime):
        at = at.date()
    return (datetime.date.today() - at).days if isinstance(at, datetime.date) else None


def resume_age(s):
    return days_since(s.get("resume_updated_on") if s.get("resume_updated_on") is not None else s.get("resume_at"))


def dob_check(dob):
    if dob and (dob > datetime.date.today() or dob.year < 1930):
        raise Problem("Please enter a real date of birth.")


def _cut(s):
    return s if len(s) <= 255 else s[:254] + "…"


def record_change(student_id, by, field, old, now):
    """One profile field changed (PortalController.recordChange). A first fill isn't history; clearing and refilling is."""
    o = "" if old is None else str(old).strip()
    n = "" if now is None else str(now).strip()
    if o == n:
        return
    if not o and db.val("SELECT COUNT(*) FROM profile_changes WHERE student_id=%s AND field=%s", student_id, field) == 0:
        return
    db.run("INSERT INTO profile_changes (student_id, field, old_value, new_value, changed_by) VALUES (%s,%s,%s,%s,%s)",
           student_id, field, _cut(o) if o else None, _cut(n) if n else None, by)


def onboarding_json(form):
    out = {}
    for f in ONBOARDING_FIELDS:
        v = (form.get(f) or "").strip()
        if len(v) > 3000:
            raise Problem("Please keep each answer under 3000 characters.")
        out[f] = v
    return json.dumps(out, ensure_ascii=False)


def serve(f):
    """A stored file inline (photos and PDFs open in the browser), never cached publicly."""
    return Response(f["data"], media_type=f["content_type"], headers={
        "Content-Disposition": "inline; filename*=UTF-8''" + quote(f["name"] or "file"),
        "Cache-Control": "private, max-age=3600"})


def add_note(student_id, enquiry_id, body, author_id):
    if body is None or not body.strip() or len(body) > 4000:
        raise Problem("A note can't be empty or over 4000 characters.")
    db.run("INSERT INTO notes (student_id, enquiry_id, author_id, body) VALUES (%s,%s,%s,%s)",
           student_id, enquiry_id, author_id, body.strip())


def active_students():
    return db.rows("SELECT u.id, u.name FROM users u JOIN students s ON s.user_id=u.id WHERE s.cancelled_on IS NULL ORDER BY u.name")


# ---------- Home ----------

@r.get("", "*")
def home(u=Depends(me)):
    m, today, now = {}, datetime.date.today(), datetime.datetime.now()
    if can(u, "enquiries"):
        m["newEnquiries"] = db.val("SELECT COUNT(*) FROM enquiries WHERE status='new'")
        m["followUps"] = db.rows("""SELECT id, name, phone, follow_up_on FROM enquiries WHERE status IN ('new','contacted') AND follow_up_on <= %s
            ORDER BY follow_up_on""", today)
    if can(u, "posts"):
        m["feedback"] = db.val("SELECT COUNT(*) FROM posts WHERE status='changes_requested'")
        m["failed"] = db.val("SELECT COUNT(*) FROM posts WHERE status='failed'")
        m["held"] = db.rows("""SELECT p.id, p.title, u.name student_name FROM posts p JOIN users u ON u.id=p.student_id
            WHERE p.status='pending_approval' AND EXISTS (SELECT 1 FROM post_comments c WHERE c.post_id=p.id
              AND c.user_id=p.student_id AND c.created_at >= p.sent_at) ORDER BY p.scheduled_at""")
        m["atRisk"] = db.rows("""SELECT a.student_id, u.name, a.linkedin_status, COUNT(p.id) upcoming FROM publishing_accounts a
            JOIN users u ON u.id=a.student_id JOIN posts p ON p.student_id=a.student_id
            WHERE a.linkedin_status IN ('not_connected','link_sent','expired')
            AND p.status IN ('pending_approval','approved','scheduled') AND p.scheduled_at BETWEEN %s AND %s
            GROUP BY a.student_id, u.name, a.linkedin_status""", now, now + datetime.timedelta(days=7))
    if u["admin"]:
        m["reviewsDue"] = db.val("SELECT COUNT(*) FROM testimonials WHERE status='pending'")
    if can(u, "referrals"):
        m["rewardsDue"] = db.val("SELECT COUNT(*) FROM referral_rewards WHERE given_on IS NULL")
    if can(u, "students"):
        m["unreadChats"] = db.val("SELECT COUNT(DISTINCT student_id) FROM messages WHERE from_client AND read_at IS NULL")
        m["expiring"] = db.rows("""SELECT s.student_id, u.name, u.phone, s.ends_on FROM subscriptions s JOIN users u ON u.id=s.student_id
            WHERE s.status='active' AND s.ends_on BETWEEN %s AND %s ORDER BY s.ends_on""", today, today + datetime.timedelta(days=7))
    m["today"] = today
    return m


# ---------- Enquiries ----------

@r.get("/enquiries", "enquiries")
def enquiries(status: str = None):
    st = blank(status)
    return dict(rows=db.rows("""SELECT e.*, p.name plan FROM enquiries e LEFT JOIN plans p ON p.id=e.plan_id
        WHERE (%s IS NULL OR e.status=%s) ORDER BY e.id DESC LIMIT 500""", st, st), status=status)


@r.get("/enquiries/{id}", "enquiries")
def enquiry(id: int):
    # Linked to a client: their LinkedIn as it is now. The COALESCEs come first: pymysql keeps the first of two same-named columns.
    e = db.row("""SELECT COALESCE(s.linkedin_url, e.linkedin_url) linkedin_url, COALESCE(s.linkedin_status, e.linkedin_status) linkedin_status,
          e.*, p.name plan, s.resume_name FROM enquiries e LEFT JOIN plans p ON p.id=e.plan_id LEFT JOIN students s ON s.user_id=e.student_id
        WHERE e.id=%s""", id)
    if not e:
        raise NotFound()
    return dict(e=e,
                notes=db.rows("SELECT n.*, u.name author FROM notes n JOIN users u ON u.id=n.author_id WHERE n.enquiry_id=%s ORDER BY n.id DESC", id),
                visits=visits.for_visitor(e.get("visitor")))


@r.post("/enquiries/{id}", "enquiries", edit=True)
def updateEnquiry(id: int, status: str = Form(...), followUpOn: str = Form(None)):
    if status not in ENQUIRY_STATUSES:
        raise Problem("Unknown status.")
    db.run("UPDATE enquiries SET status=%s, follow_up_on=%s WHERE id=%s", status, to_date(followUpOn), id)
    return go(f"/admin/enquiries/{id}", ok="Saved.")


@r.post("/enquiries/{id}/notes", "enquiries", edit=True)
def enquiryNote(id: int, body: str = Form(""), u=Depends(me)):
    add_note(None, id, body, u["id"])
    return go(f"/admin/enquiries/{id}")


@r.post("/enquiries/{id}/convert", "students", edit=True)
def convert(id: int, name: str = Form(...), email: str = Form(...), phone: str = Form(...), college: str = Form(None),
            year: str = Form(None), branch: str = Form(None), referralCode: str = Form(None), segment: str = Form("student"),
            company: str = Form(None), jobTitle: str = Form(None), experience: str = Form(None),
            linkedinStatus: str = Form("has_account"), linkedinUrl: str = Form(None)):
    """Enquiry → student, using the (editable) details on the form."""
    with db.tx():
        student_id = payments.create_student(name, email, phone, college, year, branch, referralCode,
                                             payments.Profile(segment, blank(company), blank(jobTitle), blank(experience), linkedinStatus, blank(linkedinUrl)))
        db.run("UPDATE enquiries SET status='converted', student_id=%s WHERE id=%s", student_id, id)
        db.run("UPDATE students SET visitor=(SELECT visitor FROM enquiries WHERE id=%s) WHERE user_id=%s", id, student_id)
        db.run("UPDATE notes SET student_id=%s WHERE enquiry_id=%s", student_id, id)
    return go(f"/admin/students/{student_id}?new")


# ---------- Students ----------

@r.get("/students", "students")
def students(segment: str = None, plan: str = None, college: str = None, status: str = None, referredBy: str = None):
    # status: active = plan running today, lapsed = had a plan, none = never paid, cancelled
    pl = to_int(plan)
    like = "%" + (college or "").strip() + "%"
    rows = db.rows("""
        SELECT * FROM (
          SELECT u.id, u.name, u.phone, u.email, s.segment, s.college, s.year, s.branch, s.company, s.job_title, s.linkedin_status,
            s.ref_code, r.ref_code referred_code,
            (SELECT pl.name FROM subscriptions x JOIN plans pl ON pl.id=x.plan_id WHERE x.student_id=u.id AND x.status='active' ORDER BY x.ends_on DESC LIMIT 1) plan,
            (SELECT x.plan_id FROM subscriptions x WHERE x.student_id=u.id AND x.status='active' ORDER BY x.ends_on DESC LIMIT 1) plan_id,
            (SELECT MAX(x.ends_on) FROM subscriptions x WHERE x.student_id=u.id) ends_on,
            CASE WHEN s.cancelled_on IS NOT NULL THEN 'cancelled'
                 WHEN EXISTS (SELECT 1 FROM subscriptions x WHERE x.student_id=u.id AND x.status='active' AND %s BETWEEN x.starts_on AND x.ends_on) THEN 'active'
                 WHEN EXISTS (SELECT 1 FROM subscriptions x WHERE x.student_id=u.id) THEN 'lapsed' ELSE 'none' END status
          FROM users u JOIN students s ON s.user_id=u.id LEFT JOIN students r ON r.user_id=s.referred_by
        ) t
        WHERE (%s IS NULL OR segment=%s) AND (%s IS NULL OR plan_id=%s) AND (%s IS NULL OR college LIKE %s OR company LIKE %s)
          AND (%s IS NULL OR status=%s) AND (%s IS NULL OR referred_code=%s)
        ORDER BY name""",
                   datetime.date.today(), blank(segment), blank(segment), pl, pl, blank(college), like, like,
                   blank(status), blank(status), blank(referredBy), referredBy.strip().upper() if referredBy is not None else None)
    return dict(rows=rows, allPlans=db.rows("SELECT id, name FROM plans ORDER BY sort_order"),
                f=dict(segment=segment or "", plan="" if pl is None else str(pl), college=college or "", status=status or "",
                       referredBy=referredBy or ""))


@r.post("/students", "students", edit=True)
def createStudent(name: str = Form(...), email: str = Form(...), phone: str = Form(...), college: str = Form(None),
                  year: str = Form(None), branch: str = Form(None), referralCode: str = Form(None), segment: str = Form("student"),
                  company: str = Form(None), jobTitle: str = Form(None), experience: str = Form(None),
                  linkedinStatus: str = Form("has_account")):
    sid = payments.create_student(name, email, phone, college, year, branch, referralCode,
                                  payments.Profile(segment, blank(company), blank(jobTitle), blank(experience), linkedinStatus, None))
    return go(f"/admin/students/{sid}?new")


@r.get("/students/{id}", "students")
def student(id: int, log: str = "0", u=Depends(me)):
    s = db.row("""SELECT u.id, u.name, u.email, u.phone, u.active, u.password_hash IS NOT NULL has_login, u.email_verified_at IS NOT NULL verified,
          u.last_login_at, u.login_count, u.created_at joined_at, s.*, r.ref_code referred_code, ru.name referred_name
        FROM users u JOIN students s ON s.user_id=u.id LEFT JOIN students r ON r.user_id=s.referred_by LEFT JOIN users ru ON ru.id=s.referred_by
        WHERE u.id=%s""", id)
    if not s:
        raise NotFound()
    m = dict(s=s, answers=answers(s.get("onboarding_json")), goals=GOALS, resumeDays=days_since(s.get("resume_at")),
             resumeAge=resume_age(s), resumeMissing=resumes.missing(id))
    m["subs"] = db.rows("SELECT x.*, pl.name plan FROM subscriptions x JOIN plans pl ON pl.id=x.plan_id WHERE x.student_id=%s ORDER BY x.starts_on DESC", id)
    m["staff"] = db.rows("SELECT id, name FROM users WHERE role IN ('admin','staff') AND active ORDER BY name")
    m["visits"] = visits.for_visitor(s.get("visitor"))
    m["clicks"] = visits.clicks_for(id)
    m["referrals"] = db.rows("""SELECT u.id, u.name, rr.amount, rr.due_on, rr.given_on FROM students s JOIN users u ON u.id=s.user_id
        LEFT JOIN referral_rewards rr ON rr.referred_id=s.user_id WHERE s.referred_by=%s""", id)
    m["notes"] = db.rows("""SELECT n.id, n.body, n.created_at, u.name actor FROM notes n JOIN users u ON u.id=n.author_id
        WHERE n.student_id=%s OR n.enquiry_id IN (SELECT id FROM enquiries WHERE student_id=%s) ORDER BY n.created_at DESC""", id, id)
    # One extra row says whether there's an older page.
    page = max(int(log) if log.lstrip("-").isdigit() else 0, 0)
    rows = activity.for_student(id, QUIET, page * LOG_PAGE, LOG_PAGE + 1)
    m.update(activity=rows[:LOG_PAGE], logPage=page, logOlder=len(rows) > LOG_PAGE)
    # Field label -> its changes, newest first. Shown under that field.
    history = {}
    for c in db.rows("SELECT c.*, u.name by_name FROM profile_changes c LEFT JOIN users u ON u.id=c.changed_by WHERE c.student_id=%s ORDER BY c.id DESC", id):
        history.setdefault(c["field"], []).append(c)
    m["history"] = history
    win_list = wins.list(id)
    m.update(wins=win_list, scores=wins.score_history(win_list),
             winPosts=db.rows("SELECT id, title FROM posts WHERE student_id=%s ORDER BY id DESC LIMIT 50", id))
    # Only people who can edit the client see their LinkedIn password. The ciphertext itself never leaves the server.
    if s.get("linkedin_password_enc") is not None and can(u, "students", True):
        m["linkedinPassword"] = crypto.decrypt(s["linkedin_password_enc"])
    s["linkedin_password_enc"] = True if s.get("linkedin_password_enc") is not None else None
    m.update(setupSteps=SETUP_STEPS, setupDone=setup_done(s.get("setup_json")))
    if can(u, "payments"):
        m["payments"] = db.rows("SELECT * FROM payments WHERE student_id=%s ORDER BY paid_on DESC, id DESC", id)
    if can(u, "posts"):
        m["posts"] = db.rows("SELECT id, title, status, scheduled_at FROM posts WHERE student_id=%s ORDER BY scheduled_at DESC", id)
    if can(u, "posts", True):
        pub = dict(publishing.get(id))
        pub.pop("api_key_enc", None)
        m["pub"] = pub
        m["pubUsed"] = publishing.sent_in(id, datetime.date.today().replace(day=1))  # YearMonth → first of the month
    return m


@r.post("/students/{id}", "students", edit=True)
def updateStudent(id: int, name: str = Form(...), email: str = Form(...), phone: str = Form(...), college: str = Form(None),
                  year: str = Form(None), branch: str = Form(None), linkedinUrl: str = Form(None), assignedStaffId: str = Form(None),
                  segment: str = Form("student"), company: str = Form(None), jobTitle: str = Form(None), experience: str = Form(None),
                  dob: str = Form(None), linkedinStatus: str = Form("has_account"), linkedinEmail: str = Form(""),
                  linkedinPassword: str = Form(""), u=Depends(me)):
    dob = to_date(dob)
    staff_id = to_int(assignedStaffId)
    dob_check(dob)
    if segment not in ("student", "professional"):
        raise Problem("Pick student or professional.")
    if linkedinStatus not in ("has_account", "new", "set_up"):
        raise Problem("Pick a LinkedIn status.")
    li_email = linkedinEmail.strip().lower()
    if len(li_email) > 150 or (li_email and "@" not in li_email):
        raise Problem("Enter a valid LinkedIn email.")
    if len(linkedinPassword) > 200:
        raise Problem("LinkedIn password is too long.")
    digits = re.sub(r"\D", "", phone)
    if not name.strip() or len(digits) < 10 or "@" not in email:
        raise Problem("Name, email and a 10-digit phone are required.")
    with db.tx():
        # A new email isn't proven yet: they confirm it on their next login. MySQL applies SET left to right.
        before = db.row("SELECT u.name, u.email, u.phone, s.* FROM users u JOIN students s ON s.user_id=u.id WHERE u.id=%s", id)
        if not before:
            raise NotFound()
        fields = [("name", "Name", name), ("email", "Email", email.lower()), ("phone", "Phone", digits),
                  ("dob", "Date of birth", None if dob is None else dob.isoformat()), ("segment", "Client type", segment),
                  ("job_title", "Role", jobTitle), ("company", "Company", company), ("experience", "Experience", experience),
                  ("college", "College", college), ("year", "Year", year), ("branch", "Branch", branch),
                  ("linkedin_url", "LinkedIn URL", linkedinUrl), ("linkedin_email", "LinkedIn email", li_email)]
        for col, lbl, now in fields:
            record_change(id, u["id"], lbl, before.get(col), now)
        db.run("UPDATE users SET name=%s, email_verified_at=IF(email=%s, email_verified_at, NULL), email=%s, phone=%s WHERE id=%s AND role='student'",
               name.strip(), email.strip().lower(), email.strip().lower(), digits, id)
        db.run("""UPDATE students SET segment=%s, college=%s, year=%s, branch=%s, company=%s, job_title=%s, experience=%s, linkedin_url=%s,
            assigned_staff_id=%s, dob=%s, linkedin_status=%s, linkedin_email=%s WHERE user_id=%s""",
               segment, blank(college), blank(year), blank(branch), blank(company), blank(jobTitle), blank(experience), blank(linkedinUrl),
               staff_id, dob, linkedinStatus, li_email or None, id)
        # Blank = keep the saved password. Only the fact it changed is logged.
        if linkedinPassword:
            db.run("UPDATE students SET linkedin_password_enc=%s WHERE user_id=%s", crypto.encrypt(linkedinPassword), id)
            record_change(id, u["id"], "LinkedIn password", "(hidden)" if before.get("linkedin_password_enc") is not None else None, "(changed)")
    return go(f"/admin/students/{id}", ok="Saved.")


@r.post("/students/{id}/wins/{winId}", "students", edit=True)
def markWin(id: int, winId: int, status: str = Form(...), postId: str = Form(None)):
    wins.mark(id, winId, status, to_int(postId))
    return go(f"/admin/students/{id}", ok="Win marked: " + wins.STATUS[status].lower() + ".")


@r.post("/students/{id}/resume", "students", edit=True)
def uploadResume(id: int, file: UploadFile = File(None)):
    resumes.save(id, file)
    return go(f"/admin/students/{id}", ok="Resume saved.")


@r.post("/students/{id}/resume-text", "students", edit=True)
def resumeText(id: int, action: str = Form(...), resumeText: str = Form("")):
    """Team-only resume text: "extract" reads it from the uploaded file, "save" keeps what's in the box (corrections)."""
    text = resumes.text(id) if action == "extract" else resumeText.strip()
    if len(text) > 50_000:
        raise Problem("Keep the resume text under 50,000 characters.")
    db.run("UPDATE students SET resume_text=%s WHERE user_id=%s", text or None, id)
    return go(f"/admin/students/{id}", ok="Text pulled from the resume. Check it and fix anything it got wrong."
              if action == "extract" else "Resume text saved.")


@r.post("/students/{id}/onboarding", "students", edit=True)
def saveOnboarding(id: int, projects: str = Form(""), internships: str = Form(""), achievements: str = Form(""),
                   skills: str = Form(""), tone: str = Form(""), avoid: str = Form(""), goals: str = Form(""),
                   headline: str = Form(""), goal_type: str = Form(""), goal_other: str = Form(""), conditions: str = Form("")):
    form = dict(projects=projects, internships=internships, achievements=achievements, skills=skills, tone=tone, avoid=avoid,
                goals=goals, headline=headline, goal_type=goal_type, goal_other=goal_other, conditions=conditions)
    db.run("UPDATE students SET onboarding_json=%s WHERE user_id=%s", onboarding_json(form), id)
    return go(f"/admin/students/{id}", ok="Saved. Posts are written from this.")


@r.get("/students/{id}/resume", "students")
def resume(id: int):
    return serve(resumes.file(id))


@r.get("/wins/files/{fileId}", "students")
def winFile(fileId: int):
    return serve(wins.file(fileId, None))


@r.post("/students/{id}/changes/{changeId}/delete", "students", edit=True)
def deleteChange(id: int, changeId: int):
    db.run("DELETE FROM profile_changes WHERE id=%s AND student_id=%s", changeId, id)
    return go(f"/admin/students/{id}", ok="Removed.")


@r.post("/students/{id}/changes/clear", "students", edit=True)
def clearChanges(id: int):
    db.run("DELETE FROM profile_changes WHERE student_id=%s", id)
    return go(f"/admin/students/{id}", ok="Profile history cleared.")


@r.post("/students/{id}/notes", "students", edit=True)
def studentNote(id: int, body: str = Form(""), from_: str = Form(None, alias="from"), u=Depends(me)):
    add_note(id, None, body, u["id"])
    if from_ != "chat":
        return go(f"/admin/students/{id}")
    return go(f"/admin/messages/{id}", ok="Note added to their client page.")


@r.post("/students/{id}/notes/{noteId}/delete", "students", edit=True)
def deleteNote(id: int, noteId: int):
    db.run("DELETE FROM notes WHERE id=%s AND (student_id=%s OR enquiry_id IN (SELECT id FROM enquiries WHERE student_id=%s))",
           noteId, id, id)
    return go(f"/admin/students/{id}", ok="Note deleted.")


@r.post("/students/{id}/auto-approve", "students", edit=True)
def studentAutoApprove(id: int, on: str = Form("false")):
    on = on.lower() in ("true", "on", "1", "yes")
    db.run("UPDATE students SET auto_approve=%s WHERE user_id=%s", on, id)
    if not on:
        db.run("UPDATE posts SET auto_approve_at=NULL WHERE student_id=%s AND status='pending_approval'", id)
    return go(f"/admin/students/{id}", ok="Automatic posting on." if on else "Automatic posting off: only approved posts go out.")


@r.post("/students/{id}/setup", "students", edit=True)
def saveSetup(id: int, done: list[str] = Form([])):
    """Profile setup for someone new to LinkedIn. Ticking every step marks their LinkedIn as set up."""
    steps = {k: k in done for k, _ in SETUP_STEPS}
    every = all(steps.values())
    db.run("UPDATE students SET setup_json=%s, linkedin_status=IF(%s, 'set_up', IF(linkedin_status='set_up', 'new', linkedin_status)) WHERE user_id=%s",
           json.dumps(steps), every, id)
    return go(f"/admin/students/{id}", ok="Profile setup complete." if every else "Setup progress saved.")


@r.post("/students/{id}/new-account", "students", edit=True)
def markNewAccount(id: int, isNew: str = Form("false")):
    db.run("UPDATE students SET linkedin_status=%s WHERE user_id=%s", "new" if isNew.lower() == "true" else "has_account", id)
    return go(f"/admin/students/{id}")


@r.post("/students/{id}/invite", "students", edit=True)
def invite(id: int):
    mailer.invite(id)
    return go(f"/admin/students/{id}", ok="Invite sent. The link works for 48 hours.")


@r.post("/students/{id}/cancel", "students", edit=True)
def cancel(id: int):
    return go(f"/admin/students/{id}", ok=publishing.offboard(id))


# ---------- Messages (chat with clients; mass reminders are admin only) ----------

@r.get("/messages", "students")
def inbox(u=Depends(me)):
    m = dict(rows=db.rows("""SELECT u.id, u.name, m.body, m.from_client, m.created_at, m.read_at,
          (SELECT COUNT(*) FROM messages x WHERE x.student_id=u.id AND x.from_client AND x.read_at IS NULL) unread
        FROM messages m JOIN users u ON u.id=m.student_id
        WHERE m.id IN (SELECT MAX(id) FROM messages GROUP BY student_id)
        ORDER BY unread > 0 DESC, m.id DESC LIMIT 300"""), students=active_students())
    if u["admin"]:
        m.update(scheduled=messages.scheduled(),
                 tomorrow9=datetime.datetime.combine(datetime.date.today() + datetime.timedelta(days=1), datetime.time(9, 0)),
                 birthdayText=messages.birthday_text())
    return m


# Before /messages/{id}, so "broadcast" isn't read as a client id.
@r.post("/messages/broadcast", "users")
def broadcast(audience: str = Form(...), body: str = Form(...), u=Depends(me)):
    n = messages.broadcast(audience, u["id"], body)
    return go("/admin/messages", ok=f"Sent to {n}{' client' if n == 1 else ' clients'}. Each gets it in their chat, the bell and by email.")


@r.get("/messages/{id}", "students")
def thread(id: int, u=Depends(me)):
    s = db.row("SELECT u.id, u.name, u.phone FROM users u JOIN students s ON s.user_id=u.id WHERE u.id=%s", id)
    if not s:
        raise NotFound()
    # Only someone who can reply clears "waiting for a reply"; a view-only look (or its refresh) leaves it.
    return dict(s=s, thread=messages.open(id, False, can(u, "students", True)))


@r.post("/messages/{id}", "students", edit=True)
def reply(id: int, body: str = Form(""), u=Depends(me)):
    if db.val("SELECT COUNT(*) FROM students WHERE user_id=%s", id) == 0:
        raise NotFound()
    messages.from_team(id, u["id"], body)
    return go(f"/admin/messages/{id}")


@r.post("/messages/{id}/unread", "students", edit=True)
def markUnread(id: int):
    """Their latest message counts as unread again. Back to the list: staying on the chat would read it again."""
    db.run("UPDATE messages SET read_at=NULL WHERE student_id=%s AND from_client ORDER BY id DESC LIMIT 1", id)
    return go("/admin/messages", ok="Marked as unread.")


# Scheduled messages live under /admin/scheduled, not /admin/messages/{id}, whose id is a client.

@r.post("/scheduled", "users")
def schedule(id: str = Form(None), audience: str = Form(...), body: str = Form(...), sendAt: str = Form(None), u=Depends(me)):
    sid = to_int(id)
    try:
        at = datetime.datetime.fromisoformat(sendAt) if blank(sendAt) else None
    except ValueError:
        raise Problem("Pick a date and time in the future.")
    messages.schedule(sid, audience, body, at, u["id"])
    when = f"{at:%a} {at.day} {at:%b}, {at.hour % 12 or 12}:{at:%M} {'AM' if at.hour < 12 else 'PM'}"
    return go("/admin/messages", ok=f"{'Scheduled' if sid is None else 'Saved'} for {when}. You can change it until then.")


@r.post("/birthday-message", "users")
def birthdayMessage(body: str = Form(...)):
    messages.set_birthday_text(body)
    return go("/admin/messages", ok="Birthday wish saved. It goes out at 8 AM on each client's birthday.")


@r.post("/scheduled/{id}/delete", "users")
def unschedule(id: int):
    messages.unschedule(id)
    return go("/admin/messages", ok="Deleted. It won't be sent.")


# ---------- Reviews (admin only: they go on the public site) ----------

@r.get("/reviews", "users")
def reviews():
    return dict(rows=db.rows("""SELECT t.*, u.name FROM testimonials t JOIN users u ON u.id=t.student_id
        ORDER BY t.status='pending' DESC, t.created_at DESC"""))


@r.post("/reviews/{id}", "users")
def saveReview(id: int, rating: int = Form(...), body: str = Form(...), shownAs: str = Form(...), status: str = Form(...)):
    if status not in ("pending", "approved", "hidden"):
        raise Problem("Unknown status.")
    if rating < 1 or rating > 5 or not body.strip() or len(body.strip()) > 1000 or not shownAs.strip() or len(shownAs.strip()) > 120:
        raise Problem("A review needs 1 to 5 stars, text up to 1000 characters and a name line up to 120.")
    db.run("UPDATE testimonials SET rating=%s, body=%s, shown_as=%s, approved_at=IF(%s='approved', COALESCE(approved_at, %s), NULL), status=%s WHERE id=%s",
           rating, body.strip(), shownAs.strip(), status, datetime.datetime.now(), status, id)
    return go("/admin/reviews", ok="Saved. It's on the home page now." if status == "approved" else "Saved. It's not on the site.")


# ---------- Publishing (per student, needs posts: edit) ----------

@r.post("/students/{id}/publishing/key", "posts", edit=True)
def setKey(id: int, apiKey: str = Form(...)):
    publishing.set_key(id, apiKey)
    return go(f"/admin/students/{id}", ok="Key saved (encrypted). Press Refresh status after LinkedIn is connected.")


@r.post("/students/{id}/publishing/connect", "posts", edit=True)
def connectLink(id: int):
    return go(f"/admin/students/{id}", connectUrl=config.BASE_URL + "/connect/" + publishing.connect_link(id))


@r.post("/students/{id}/publishing/refresh", "posts", edit=True)
def refresh(id: int):
    try:
        return go(f"/admin/students/{id}", ok="LinkedIn status: " + publishing.refresh(id).replace("_", " "))
    except Problem:
        raise
    except Exception as e:  # Java's IllegalStateException from the provider: shown, not a crash
        return go(f"/admin/students/{id}", error=str(e))
