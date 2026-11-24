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

