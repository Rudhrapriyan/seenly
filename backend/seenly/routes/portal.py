"""Student portal (PortalController.java). Every query is scoped to the logged-in student's id; ids from the URL are only
ever looked up together with it, so a student can never reach someone else's records.
Drafts are internal and never shown. Provider details are never shown either.
The static helpers (answers, GOALS, IDEAS, SETUP_STEPS, record_change, serve, ...) are shared with the admin and account routes."""
import json
import re
from datetime import date, datetime, timedelta
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from .. import config, crypto, db, mailer, messages, payments, posts, publishing, resume_details, resumes, wins
from ..web import Problem, check_password, failed, go, hash_password, student

r = APIRouter(dependencies=[Depends(student)])

# Profile setup for clients new to LinkedIn: [key, label]. They create the account themselves; we write the rest.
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

# What the client wants LinkedIn to do for them. Drives what we write when they have nothing new to share.
GOALS = {"internship": "Land an internship", "placement": "Get placed", "first_job": "Land my first job",
         "switch": "Switch jobs", "promotion": "Grow in my current role", "clients": "Win clients or freelance work",
         "name": "Build a name in my field", "other": "Other"}

# Post ideas per goal, for months with no fresh project or win. Shown to staff in the post editor.
IDEAS = {
    "": ["What I'm learning this month and why", "A mistake I made and what it taught me", "A tool or habit that saves me time",
         "My take on a recent change in my field", "Someone whose work I learn from, and what I took from it"],
    "internship": ["The skill I'm building for my first internship", "A small project I built to learn X", "What I'd bring to a team as an intern",
                   "Questions I'd ask a recruiter", "What I learned from a senior's internship story"],
    "placement": ["How I'm preparing for placements, honestly", "The DSA/aptitude topic that finally clicked", "My resume, before and after",
                  "A mock interview that went wrong", "What my final-year project taught me about real work"],
    "first_job": ["What I'm looking for in my first role", "A project that shows how I work", "What college didn't teach me",
                  "How I learn a new tool in a week", "Lessons from my internship I'd take to a job"],
    "switch": ["Why I'm looking at my next role", "Something I shipped that I'm proud of", "What I've learned in N years in my field",
               "A problem I solved at work, without naming the client", "The skills I'm building for the next step"],
    "promotion": ["A result my team delivered and my part in it", "How I mentor juniors", "A process I improved",
                  "What leading a small project taught me", "A lesson from a hard week at work"],
    "clients": ["A before/after from my work", "The question every client asks me", "How I price and scope a job",
                "A common mistake I fix for clients", "What a good brief looks like"],
    "name": ["My opinion on a trend in my field", "A breakdown of how something in my field works", "Three resources I recommend",
             "Myths in my field", "What I'd tell someone starting out"],
}

# Profile fields a client can change: [column, label]. Changes are logged to profile_changes for the team.
PROFILE_FIELDS = [["phone", "Phone"], ["college", "College"], ["year", "Year"], ["branch", "Branch"], ["company", "Company"],
                  ["job_title", "Role"], ["experience", "Experience"], ["linkedin_email", "LinkedIn email"], ["dob", "Date of birth"]]

# The student row as the portal pages may see it. Team notes, the encrypted password and the resume text stay on the server.
VISIBLE = ("user_id", "name", "email", "phone", "segment", "college", "year", "branch", "company", "job_title", "experience",
           "linkedin_url", "linkedin_status", "ref_code", "ref_clicks", "auto_approve", "linkedin_email", "dob",
           "resume_name", "resume_at", "resume_updated_on")


def _json(text):
    if text is None:
        return {}
    try:
        v = json.loads(text)
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


def setup_done(json_text):
    return _json(json_text)


def answers(json_text):
    return _json(json_text)


def profile_complete(s):
    """Enough of About me filled in for us to write without a call."""
    a = answers(s.get("onboarding_json"))
    return bool((a.get("goal_type") or "").strip() and (a.get("skills") or "").strip()
                and ((a.get("projects") or "") + (a.get("achievements") or "")).strip())


def onboarding_json(form):
    """The onboarding form's answers as stored JSON. Shared with the team's edit on the client page."""
    out = {}
    for f in ONBOARDING_FIELDS:
        v = (form.get(f) or "").strip()
        if len(v) > 3000:
            raise Problem("Please keep each answer under 3000 characters.")
        out[f] = v
    return json.dumps(out, ensure_ascii=False)


def month(m):
    """?m=2026-11 from the calendar's arrows; anything else (a hand-typed or broken link) shows this month. First day of it."""
    if m and re.fullmatch(r"\d{4}-\d{2}", m) and 1 <= int(m[5:]) <= 12:
        return date(int(m[:4]), int(m[5:]), 1)
    return date.today().replace(day=1)


def _next_month(d):
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def days_since(at):
    """Whole days from a timestamp to today, for "updated N days ago". None when there's no timestamp."""
    if isinstance(at, datetime):
        at = at.date()
    return (date.today() - at).days if isinstance(at, date) else None


def resume_age(s):
    """Days since the resume's content last changed: the client's date if they gave one, else the upload."""
    return days_since(s.get("resume_updated_on") if s.get("resume_updated_on") is not None else s.get("resume_at"))


def dob_check(dob):
    """A real date of birth: not in the future, not before 1930."""
    if dob is not None and (dob > date.today() or dob.year < 1930):
        raise Problem("Please enter a real date of birth.")


def _cut(s):
    return s if len(s) <= 255 else s[:254] + "…"


def record_change(student_id, by, field, old, now):
    """One profile field changed, for the history under that field on the client page. by None = the client. No-op if unchanged.
    A first fill (empty to a value) isn't history. Clearing a value is, and so is filling it again after that."""
    o = "" if old is None else str(old).strip()
    n = "" if now is None else str(now).strip()
    if o == n:
        return
    if not o and db.val("SELECT COUNT(*) FROM profile_changes WHERE student_id=%s AND field=%s", student_id, field) == 0:
        return
    db.run("INSERT INTO profile_changes (student_id, field, old_value, new_value, changed_by) VALUES (%s,%s,%s,%s,%s)",
           student_id, field, _cut(o) if o else None, _cut(n) if n else None, by)


def serve(f):
    """Streams an attached file inline (photos and PDFs open in the browser) and never lets it be cached publicly."""
    return Response(f["data"], media_type=f["content_type"], headers={
        "Content-Disposition": f"inline; filename*=UTF-8''{quote(f['name'] or 'file')}",
        "Cache-Control": "private, max-age=3600"})


def shown_as(s):
    """First name plus what they study or do, e.g. "Ravi, CSE, PSG College of Technology". Admin can change it."""
    parts = [s["name"].strip().split()[0]]
    for k in (("job_title", "company") if s.get("segment") == "professional" else ("branch", "college")):
        if s.get(k) is not None and str(s[k]).strip():
            parts.append(str(s[k]).strip())
    return ", ".join(parts)[:120]


def reach_out(student_id, message):
    """A logged-in client asking the team for something: lands in Enquiries (linked to them) and pings admins + their staff."""
    s = db.row("""SELECT u.name, u.phone, u.email, s.segment, s.college, s.year, s.branch, s.company, s.job_title, s.experience,
                  s.linkedin_status, s.linkedin_url, s.assigned_staff_id FROM users u JOIN students s ON s.user_id=u.id WHERE u.id=%s""", student_id)
    eid = db.run("""INSERT INTO enquiries (name, phone, email, segment, college, year, branch, company, job_title, experience, linkedin_status,
                    linkedin_url, message, student_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                 s["name"], s["phone"], s["email"], s["segment"], s["college"], s["year"], s["branch"], s["company"], s["job_title"],
                 s["experience"], "new" if s["linkedin_status"] == "new" else "has_account", s["linkedin_url"], message, student_id)
    msg = f"Message from {s['name']}: " + (message[:120] + "…" if len(message) > 120 else message)
    mailer.notify_admins("enquiry", msg, f"Message from {s['name']} ({s['phone']}, {s['email']})\n\n{message}", f"/admin/enquiries/{eid}")
    if s["assigned_staff_id"] is not None:
        mailer.notify(s["assigned_staff_id"], "enquiry", msg, f"/admin/enquiries/{eid}")


def password_problem(password, confirm):
    # ponytail: copy of AccountController.passwordProblem (3 rules) so this module doesn't import the account routes.
    if len(password) < 8:
        return "Use at least 8 characters."
    if len(password) > 72:
        return "That's too long (72 characters max)."
    if password != confirm:
        return "The two passwords don't match."
    return None


def _student(uid):
    return db.row("SELECT u.name, u.email, u.phone, s.* FROM users u JOIN students s ON s.user_id=u.id WHERE u.id=%s", uid)


def _visible(s):
    out = {k: s.get(k) for k in VISIBLE}
    out["has_resume"] = s.get("resume_path") is not None
    out["has_linkedin_password"] = s.get("linkedin_password_enc") is not None
    return out


def _tell_team(s, type_, msg, where):
    """Bell + email to admins and the client's assigned staff. "#section" links into the client's page; "/..." is a full link."""
    link = where if where.startswith("/") else f"/admin/students/{s['user_id']}{where}"
    mailer.notify_admins(type_, msg, None, link)
    if s.get("assigned_staff_id") is not None:
        mailer.notify(s["assigned_staff_id"], type_, msg, link)


def _date(v, error):
    if not v:
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise Problem(error)


def _own_post(id, uid):
    p = posts.get(id)
    if p["student_id"] != uid or p["status"] == "draft":
        raise posts.NotFound()
    return p


async def _form(request: Request):
    return dict(await request.form())


# ---------- pages ----------

@r.get("")
def dashboard(me=Depends(student)):
    uid = me["id"]
    s = _student(uid)
    soon = datetime.now() + timedelta(hours=12)
    pending = db.rows("""SELECT id, title, body, status, scheduled_at, auto_approve_at FROM posts WHERE student_id=%s
                         AND status IN ('pending_approval','changes_requested') ORDER BY status='changes_requested', COALESCE(auto_approve_at, scheduled_at)""", uid)
    for p in pending:
        p["urgent"] = p["auto_approve_at"] is not None and p["auto_approve_at"] < soon
    return dict(
        student=_visible(s),
        plan=db.row("""SELECT pl.name, pl.posts_per_month, s.ends_on FROM subscriptions s JOIN plans pl ON pl.id=s.plan_id
                       WHERE s.student_id=%s AND s.status='active' ORDER BY s.ends_on DESC LIMIT 1""", uid),
        used=posts.used_in(uid, date.today().replace(day=1)),
        limit=posts.posts_per_month(uid),
        next=db.row("""SELECT id, title, scheduled_at FROM posts WHERE student_id=%s AND status IN ('approved','scheduled') AND scheduled_at > %s
                       ORDER BY scheduled_at LIMIT 1""", uid, datetime.now()),
        pending=pending,
        rewards=db.val("SELECT COALESCE(SUM(amount),0) FROM referral_rewards WHERE referrer_id=%s", uid),
        credit=payments.credit_due(uid),
        refLink=f"{config.BASE_URL}/r/{s['ref_code']}",
        linkedin=(publishing.get(uid) or {}).get("linkedin_status"),
        setupSteps=SETUP_STEPS,
        setupDone=setup_done(s.get("setup_json")),
        stats=wins.stats(uid, wins.list(uid), profile_complete(s)),
        review=db.row("SELECT rating, body, status FROM testimonials WHERE student_id=%s", uid),
        unreadChat=db.val("SELECT COUNT(*) FROM messages WHERE student_id=%s AND NOT from_client AND read_at IS NULL", uid),
    )


@r.get("/calendar")
def calendar(m: str = None, me=Depends(student)):
    first = month(m)
    rows = db.rows("""SELECT id, title, status, scheduled_at FROM posts WHERE student_id=%s AND status <> 'draft'
                      AND scheduled_at >= %s AND scheduled_at < %s ORDER BY scheduled_at""", me["id"], first, _next_month(first))
    return dict(weeks=posts.calendar(first, rows), pending=posts.pending(rows), month=first.strftime("%Y-%m"))


@r.get("/posts/{id}")
def post(id: int, me=Depends(student)):
    p = _own_post(id, me["id"])
    p.pop("error", None)  # admin-only
    p.pop("provider_post_id", None)
    comments = db.rows("""SELECT c.body, c.created_at, u.name, u.role FROM post_comments c JOIN users u ON u.id=c.user_id
                          WHERE c.post_id=%s ORDER BY c.id""", id)
    return dict(post=p, comments=comments)


@r.get("/wins")
def wins_page(me=Depends(student)):
    uid = me["id"]
    lst = wins.list(uid)
    return dict(wins=lst, stats=wins.stats(uid, lst, profile_complete(_student(uid))), kinds=list(wins.KINDS.items()),
                metrics=wins.metrics(uid), form={"kind": "certificate"}, errors={})


@r.get("/wins/files/{id}")
def winFile(id: int, me=Depends(student)):
    return serve(wins.file(id, me["id"]))


@r.get("/onboarding")
def onboarding(me=Depends(student)):
    s = _student(me["id"])
    return dict(student=_visible(s), answers=answers(s.get("onboarding_json")), goals=list(GOALS.items()),
                resumeDays=days_since(s.get("resume_at")), resumeAge=resume_age(s), today=date.today())


@r.get("/profile")
def profile(me=Depends(student)):
    return dict(student=_visible(_student(me["id"])), today=date.today())


@r.get("/resume")
def resume(me=Depends(student)):
    return serve(resumes.file(me["id"]))


@r.get("/resume/details")
def resumeDetails(me=Depends(student)):
    """What the saved resume says, sorted into About you fields. Reads only; the client saves the form."""
    if _student(me["id"]).get("resume_path") is None:
        return {"error": "Upload your resume first."}
    try:
        text = resumes.text(me["id"])
        fields = resume_details.extract(text)
        url = resume_details.linkedin_url(resumes.links(me["id"]) + "\n" + text)
        if url:
            fields["linkedin_url"] = url
        return {"fields": fields}
    except Problem as e:
        return {"error": str(e)}


@r.get("/messages")
def chat(me=Depends(student)):
    return dict(thread=messages.open(me["id"], True, True))


# ---------- actions (function names are the Java method names: they are the activity-log actions) ----------

@r.post("/posts/{id}/approve")
def approve(id: int, me=Depends(student)):
    posts.approve(id, me["id"])
    delayed = posts.get(id)["status"] == "failed"
    return go(f"/app/posts/{id}", ok="Approved. Posting is delayed, our team is on it." if delayed else "Approved. We'll post it on the scheduled date.")


@r.post("/posts/{id}/changes")
def changes(id: int, feedback: str = Form(...), me=Depends(student)):
    if len(feedback) > 2000:
        raise Problem("Please keep feedback under 2000 characters.")
    posts.request_changes(id, me["id"], feedback)
    return go(f"/app/posts/{id}", ok="Thanks. We'll update the post and send it back to you.")


@r.post("/posts/{id}/comment")
def comment(id: int, body: str = Form(""), me=Depends(student)):
    _own_post(id, me["id"])
    if not body.strip() or len(body) > 2000:
        raise Problem("A message can't be empty or over 2000 characters.")
    posts.student_message(id, me["id"], body.strip())
    return go(f"/app/posts/{id}")  # Java: #comments; a hash would stop the in-place reload


@r.post("/wins")
def shareWin(request: Request, kind: str = Form(""), title: str = Form(""), note: str = Form(""), metric: str = Form(""),
             score: str = Form(""), outOf: str = Form(""), files: list[UploadFile] = File(None), me=Depends(student)):
    files = [f for f in (files or []) if f.filename]
    errors = wins.problems(kind, title, note, metric, score, outOf, files)
    if errors:
        # Same page, everything they typed still there, each problem next to its field.
        failed(request)
        msg = "One thing to fix before this can be sent." if len(errors) == 1 else f"{len(errors)} things to fix before this can be sent."
        return JSONResponse({"error": msg, "errors": errors}, 422)
    wins.share(me["id"], kind, title, note, metric, score, outOf, files)
    s = _student(me["id"])
    _tell_team(s, "win", f"{s['name']} shared a win: {title.strip()}", "#wins")
    return go("/app/wins", ok="Sent to your writer. We'll tell you when it becomes a post.")


@r.post("/onboarding")
def saveOnboarding(form: dict = Depends(_form), me=Depends(student)):
    ans = onboarding_json(form)
    linkedin = (form.get("linkedin_url") or "").strip()
    if linkedin and not re.fullmatch(r"https://(www\.|in\.)?linkedin\.com/in/[A-Za-z0-9_%\-]+/?", linkedin):
        raise Problem("LinkedIn URL should look like https://www.linkedin.com/in/your-name")
    record_change(me["id"], None, "LinkedIn URL", _student(me["id"]).get("linkedin_url"), linkedin)
    db.run("UPDATE students SET onboarding_json=%s, linkedin_url=%s WHERE user_id=%s", ans, linkedin or None, me["id"])
    return go("/app/onboarding", ok="Saved. We'll use this to write your posts, so they sound like you.")


@r.post("/profile")
def saveProfile(phone: str = Form(...), college: str = Form(""), year: str = Form(""), branch: str = Form(""), company: str = Form(""),
                jobTitle: str = Form(""), experience: str = Form(""), linkedinEmail: str = Form(""), linkedinPassword: str = Form(""),
                dob: str = Form(""), me=Depends(student)):
    dob = _date(dob, "Please enter a real date of birth.")
    dob_check(dob)
    if len(company) > 150 or len(jobTitle) > 150 or len(experience) > 20:
        raise Problem("One of the fields is too long.")
    digits = re.sub(r"\D", "", phone)
    if not 10 <= len(digits) <= 13:
        raise Problem("Please enter a valid phone number.")
    if len(college) > 150 or len(year) > 10 or len(branch) > 100:
        raise Problem("One of the fields is too long.")
    li_email = linkedinEmail.strip().lower()
    if len(li_email) > 150 or (li_email and "@" not in li_email):
        raise Problem("Please enter a valid LinkedIn email.")
    if len(linkedinPassword) > 200:
        raise Problem("LinkedIn password is too long.")
    uid = me["id"]
    with db.tx():
        before = _student(uid)
        after = dict(phone=digits, college=college.strip(), year=year.strip(), branch=branch.strip(), company=company.strip(),
                     job_title=jobTitle.strip(), experience=experience.strip(), linkedin_email=li_email, dob="" if dob is None else dob.isoformat())
        db.run("UPDATE users SET phone=%s WHERE id=%s", digits, uid)
        db.run("""UPDATE students SET college=%s, year=%s, branch=%s, company=%s, job_title=%s, experience=%s, linkedin_email=%s, dob=%s
                  WHERE user_id=%s""", after["college"], after["year"], after["branch"], after["company"], after["job_title"],
               after["experience"], li_email or None, dob, uid)
        changed = []
        for col, label in PROFILE_FIELDS:
            old = "" if before.get(col) is None else str(before[col])
            if old == after[col]:
                continue
            changed.append(label)
            record_change(uid, None, label, old, after[col])
        # Blank password field = keep the saved one. The value itself is never logged, only that it changed.
        if linkedinPassword:
            db.run("UPDATE students SET linkedin_password_enc=%s WHERE user_id=%s", crypto.encrypt(linkedinPassword), uid)
            changed.append("LinkedIn password")
            record_change(uid, None, "LinkedIn password", "(hidden)" if before.get("linkedin_password_enc") is not None else None, "(changed)")
        if changed:
            _tell_team(before, "profile", f"{before['name']} updated their profile: {', '.join(changed)}", "#details")
    return go("/app/profile", ok="Profile saved.")


@r.post("/resume")
def uploadResume(file: UploadFile = File(None), updatedOn: str = Form(""), back: str = Form(""), me=Depends(student)):
    uid = me["id"]
    upload = file is not None and bool(file.filename)
    # No file: just the "last updated" date for the resume already saved.
    if not upload and _student(uid).get("resume_path") is None:
        raise Problem("Choose a file to upload.")
    resumes.set_updated_on(uid, _date(updatedOn, "Please enter a real date for when you last updated your resume."))
    if upload:
        resumes.save(uid, file)
        s = _student(uid)
        _tell_team(s, "profile", f"{s['name']} uploaded a resume", "#details")
    # Java: #resume on the redirect; a hash would stop the in-place reload.
    return go("/app/onboarding" if back == "onboarding" else "/app/profile", ok="Resume saved. Your writer can see it." if upload else "Saved.")


@r.post("/resume/remove")
def removeResume(me=Depends(student)):
    resumes.remove(me["id"])
    return go("/app/profile", ok="Resume removed.")


@r.post("/linkedin-login/remove")
def removeLinkedinLogin(me=Depends(student)):
    uid = me["id"]
    with db.tx():
        before = _student(uid)
        db.run("UPDATE students SET linkedin_email=NULL, linkedin_password_enc=NULL WHERE user_id=%s", uid)
        db.run("INSERT INTO profile_changes (student_id, field, old_value, new_value) VALUES (%s,%s,%s,%s)",
               uid, "LinkedIn login", before.get("linkedin_email"), "(removed)")
        _tell_team(before, "profile", f"{before['name']} removed their saved LinkedIn login", "#details")
    return go("/app/profile", ok="Your LinkedIn login is removed from Sync.")


@r.post("/messages")
def sendMessage(body: str = Form(""), me=Depends(student)):
    uid = me["id"]
    messages.from_client(uid, body)
    s = _student(uid)
    b = body.strip()
    _tell_team(s, "message", f"Message from {s['name']}: " + (b[:120] + "…" if len(b) > 120 else b), f"/admin/messages/{uid}")
    return go("/app/messages")


@r.post("/review")
def review(rating: int = Form(...), body: str = Form(""), me=Depends(student)):
    """The client's review of Sync. Sending again replaces it and it waits for approval again."""
    b = body.strip()
    if not 1 <= rating <= 5:
        raise Problem("Pick 1 to 5 stars.")
    if not 20 <= len(b) <= 1000:
        raise Problem("Write 20 to 1000 characters about your experience.")
    uid = me["id"]
    s = _student(uid)
    db.run("""INSERT INTO testimonials (student_id, rating, body, shown_as) VALUES (%s,%s,%s,%s)
              ON DUPLICATE KEY UPDATE rating=VALUES(rating), body=VALUES(body), status='pending', approved_at=NULL, created_at=CURRENT_TIMESTAMP""",
           uid, rating, b, shown_as(s))
    mailer.notify_admins("review", f"{s['name']} wrote a review ({rating}★)", f"{s['name']} wrote:\n\n{b}", "/admin/reviews")
    return go("/app", ok="Thank you! We'll put it on our site once the team has had a look.")


@r.post("/auto-approve")
def autoApprove(on: bool = Form(False), me=Depends(student)):
    uid = me["id"]
    db.run("UPDATE students SET auto_approve=%s WHERE user_id=%s", on, uid)
    if not on:
        db.run("UPDATE posts SET auto_approve_at=NULL WHERE student_id=%s AND status='pending_approval'", uid)
    return go("/app/profile", ok="Automatic posting is on. Posts you don't reply to go out as planned." if on
              else "Automatic posting is off. Only posts you approve will go out.")


@r.post("/password")
def password(current: str = Form(...), password: str = Form(...), confirm: str = Form(...), me=Depends(student)):
    if not check_password(current, db.val("SELECT password_hash FROM users WHERE id=%s", me["id"])):
        raise Problem("Your current password is wrong.")
    problem = password_problem(password, confirm)
    if problem:
        raise Problem(problem)
    db.run("UPDATE users SET password_hash=%s WHERE id=%s", hash_password(password), me["id"])
    return go("/app/profile", ok="Password changed.")
