"""Wins: what a client tells their writer (a certificate, a project, a score) (Wins.java). Append-only for the client, so the
team sees every version. Also works out the streak, level and badges shown to the client.
Files are UploadFiles; they are private blobs: never at /uploads, they go out only through the checked routes."""
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from . import blobs, db
from .web import Problem

KINDS = {"certificate": "Certificate", "project": "Project", "internship": "Internship or job", "score": "Score or result",
         "award": "Award or rank", "event": "Event or talk", "other": "Something else"}

STATUS = {"sent": "Sent", "seen": "Your writer has it", "used": "In a post"}

LEVELS = [(0, "Getting started"), (3, "On the radar"), (8, "Rising"), (15, "Standout"), (30, "Top of the feed")]  # (wins needed, name)

MAX_FILES = 6
TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/heic": ".heic", "application/pdf": ".pdf"}


def _plain(d):
    """BigDecimal.stripTrailingZeros().toPlainString()"""
    return format(d.normalize(), "f")


def problems(kind, title, note, metric, score, out_of, files):
    """Field name -> what's wrong with it, in form order. Empty when the win can be saved. The page shows each next to its field."""
    p = {}
    if kind not in KINDS:
        p["kind"] = "Pick what kind of win this is."
    t = title.strip()
    if not t:
        p["title"] = "Say what happened in one line."
    elif len(t) < 3:
        p["title"] = "Add a few more words so your writer knows what happened."
    elif len(t) > 150:
        p["title"] = f"Keep it to one line, up to 150 characters (now {len(t)})."
    if len(note.strip()) > 3000:
        p["note"] = f"Keep the details under 3000 characters (now {len(note.strip())})."
    if kind == "score":
        m = metric.strip()
        if not m:
            p["metric"] = "Say what was scored, e.g. Semester 5 CGPA."
        elif len(m) > 80:
            p["metric"] = "Keep this under 80 characters."
        s, of = number(score), number(out_of)
        if not score.strip():
            p["score"] = "Enter your score."
        elif s is None:
            p["score"] = "Enter a number, like 75 or 8.2 (up to 2 decimals)."
        if out_of.strip() and (of is None or of == 0):
            p["outOf"] = "Enter the total as a number above 0, like 100 or 10."
        if s is not None and of is None and not out_of.strip() and "%" in score:
            of = Decimal(100)
        if s is not None and of is not None and of > 0 and s > of:
            p["score"] = f"Your score can't be more than the total ({_plain(of)})."
    files = _real(files)
    total = 0
    if len(files) > MAX_FILES:
        p["files"] = f"Attach up to {MAX_FILES} files at a time (you picked {len(files)})."
    for f in files:
        total += blobs.size(f)
        bad = file_problem(f)
        if bad is not None:
            p.setdefault("files", bad)
    if total > 40 * 1024 * 1024:
        p.setdefault("files", "These files add up to more than 40 MB. Send fewer at a time.")
    return p


def share(student_id, kind, title, note, metric, score, out_of, files):
    p = problems(kind, title, note, metric, score, out_of, files)
    if p:
        raise Problem(next(iter(p.values())))
    title, note = title.strip(), note.strip()
    s = of = m = None
    with db.tx():
        if kind == "score":
            m = metric.strip()
            s = number(score)
            of = (Decimal(100) if "%" in score else None) if not out_of.strip() else number(out_of)
            # Scored this before: keep the earlier spelling, and its total when none was given, so the scores line up.
            prev = db.row("SELECT metric, out_of FROM wins WHERE student_id=%s AND metric=%s ORDER BY id DESC LIMIT 1", student_id, m)  # ci collation
            if prev is not None:
                m = prev["metric"]
                if of is None:
                    of = prev["out_of"]
        # created_at from the app's clock (IST), the same one the streak's weeks are counted in, whatever the DB's time zone.
        wid = db.run("INSERT INTO wins (student_id, kind, title, note, metric, score, out_of, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                     student_id, kind, title, note or None, m, s, of, datetime.now())
        # Files are rows too, so they roll back with the win if anything fails.
        for f in _real(files):
            t = type_of(f)
            name = str(uuid.uuid4()) + TYPES[t]
            blobs.put(name, t, False, f)
            original = f.filename if f.filename and f.filename.strip() else "file"
            db.run("INSERT INTO win_files (win_id, path, name, content_type) VALUES (%s,%s,%s,%s)", wid, name, original[:150], t)
        return wid


def _real(files):
    return [f for f in files or [] if f is not None and not isinstance(f, str) and blobs.size(f) > 0]


def number(v):
    """A plain number from 0 to under a million with at most 2 decimals ("75%" counts as 75), or None."""
    s = re.sub(r"%$", "", v.strip()).strip()
    if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", s):  # what Java's BigDecimal parses
        return None
    try:
        n = Decimal(s)
    except InvalidOperation:
        return None
    return None if n < 0 or -n.as_tuple().exponent > 2 or n >= 1_000_000 else n


def type_of(f):
    """The file's real type for our purposes: some phones and Windows send HEIC photos as image/heif or with no type at all."""
    t, n = str(f.content_type), str(f.filename).lower()
    heic_name = n.endswith(".heic") or n.endswith(".heif")
    if t == "image/heif" or (heic_name and t in ("", "None", "application/octet-stream")):
        return "image/heic"
    return t


def file_problem(f):
    """What's wrong with one attached file, or None. The browser's content type is a claim; the first bytes have to agree with it."""
    name = f.filename if f.filename is not None else "A file"
    t = type_of(f)
    if t not in TYPES:
        return f"{name} isn't a photo (JPG, PNG, WebP, HEIC) or a PDF."
    if blobs.size(f) > blobs.MAX:
        return f"{name} is over 5 MB."
    try:
        f.file.seek(0)
        head = f.file.read(12)
        f.file.seek(0)
    except OSError:
        return f"{name} couldn't be read. Try attaching it again."
    ok = {"image/png": head.startswith(b"\x89PNG"),
          "image/jpeg": head[:2] == b"\xff\xd8",
          "image/webp": head.startswith(b"RIFF") and head[8:12] == b"WEBP",
          "image/heic": head[4:8] == b"ftyp"}.get(t, head.startswith(b"%PDF"))
    return None if ok else f"{name} doesn't look like the file type it says it is."


def list(student_id):  # noqa: A001 - Java name
    """Newest first, each with its files, a display score and a status label."""
    wins = db.rows("""SELECT w.*, p.title post_title FROM wins w LEFT JOIN posts p ON p.id=w.post_id
        WHERE w.student_id=%s ORDER BY w.id DESC""", student_id)
    files = {}
    for f in db.rows("""SELECT f.id, f.win_id, f.name, f.content_type FROM win_files f JOIN wins w ON w.id=f.win_id
            WHERE w.student_id=%s ORDER BY f.id""", student_id):
        files.setdefault(f["win_id"], []).append(f)
    for w in wins:
        w["files"] = files.get(w["id"], [])
        w["kind_label"] = KINDS.get(w["kind"], "Win")
        w["status_label"] = STATUS.get(w["status"])
        if w["score"] is not None:
            w["display"] = display(w["score"], w["out_of"])
    return wins


def file(file_id, student_id):
    """One file, only if it belongs to this student (or to anyone, when student_id is None: staff)."""
    from .posts import NotFound
    f = db.row("SELECT f.*, w.student_id FROM win_files f JOIN wins w ON w.id=f.win_id WHERE f.id=%s", file_id)
    if f is None or (student_id is not None and f["student_id"] != student_id):
        raise NotFound()
    f["data"] = blobs.data(f["path"])
    return f


def display(score, out_of):
    s = _plain(score)
    if out_of is None:
        return s
    if out_of == 100:
        return s + "%"
    return f"{s} / {_plain(out_of)}"


def score_history(newest_first):
    """Every score grouped by what was scored (case-insensitive), oldest first, each with its change from the one before."""
    groups = {}
    for w in reversed(newest_first):
        if w.get("score") is None:
            continue
        metric = w["metric"]
        g = groups.setdefault(metric.strip().lower(), {"metric": metric, "entries": []})
        entries = g["entries"]
        e = {"display": w.get("display"), "created_at": w.get("created_at"), "id": w.get("id")}
        last = entries[-1] if entries else None
        # Only compare like with like: both with a total (as percentages) or both without.
        if last is not None and (last.get("out_of") is None) == (w.get("out_of") is None):
            a, a_of, b, b_of = last["score"], last.get("out_of"), w["score"], w.get("out_of")
            # Same total (or none): plain difference, 8.2/10 -> 8.5/10 is 0.3. Different totals: percentage points.
            same = a_of is None or a_of == b_of
            delta = b - a if same else _pct(b, b_of) - _pct(a, a_of)
            e["delta"] = _plain(abs(delta))
            e["up"] = (delta > 0) - (delta < 0)
            e["unit"] = "" if same else " percentage points"
        e["score"] = w["score"]
        if w.get("out_of") is not None:
            e["out_of"] = w["out_of"]
        entries.append(e)
        g["latest"] = e
    return [*groups.values()]


def _pct(score, out_of):
    """Score as a percentage of its total, so 7/10 then 75/100 reads as 5 percentage points."""
    return (score * 100 / out_of).quantize(Decimal("0.01"), ROUND_HALF_UP)


def _monday(d):
    return d - timedelta(days=d.weekday())


def streak(weeks_with_wins, today):
    """Weeks in a row (Monday to Sunday) with at least one win, counting back from this week, or from last week if
    nothing yet this week, so the streak only breaks once a whole week is missed."""
    week = _monday(today)
    if week not in weeks_with_wins:
        week -= timedelta(weeks=1)
    n = 0
    while week in weeks_with_wins:
        n += 1
        week -= timedelta(weeks=1)
    return n


def stats(student_id, wins, profile_complete):
    """Streak, last 8 weeks, level and badges for the client's own view."""
    today = date.today()
    weeks = {_monday(w["created_at"].date()) for w in wins}
    this_week = _monday(today)
    last8 = [this_week - timedelta(weeks=i) in weeks for i in range(7, -1, -1)]
    total = len(wins)
    level, nxt = LEVELS[0], None
    for i, lv in enumerate(LEVELS):
        if total >= lv[0]:
            level, nxt = lv, LEVELS[i + 1] if i + 1 < len(LEVELS) else None
    scores = score_history(wins)
    climbed = any(e.get("up") == 1 for g in scores for e in g["entries"])
    st = streak(weeks, today)
    badges = [
        _badge("First win", "Share your first win", "/app/wins#share", "star", total >= 1),
        _badge("Profile ready", "Fill in About me", "/app/onboarding", "user", profile_complete),
        _badge("Certified", "Share a certificate", "/app/wins#share", "cert", any(w["kind"] == "certificate" for w in wins)),
        _badge("On a roll", "Share something 3 weeks in a row", "/app/wins#share", "flame", st >= 3),
        _badge("Climber", "Beat one of your earlier scores", "/app/wins#share", "up", climbed),
        _badge("In the feed", "Have a win turned into a post", None, "feed", any(w["status"] == "used" for w in wins)),
        _badge("Ten wins", "Share 10 wins", "/app/wins#share", "ten", total >= 10),
    ]
    return {
        "total": total, "streak": st, "sharedThisWeek": this_week in weeks, "last8": last8,
        "level": level[1], "rank": LEVELS.index(level), "next": None if nxt is None else nxt[1],
        "toNext": 0 if nxt is None else nxt[0] - total,
        "pct": 100 if nxt is None else (total - level[0]) * 100 // (nxt[0] - level[0]),
        "badges": badges,
        "posts": db.val("SELECT COUNT(*) FROM posts WHERE student_id=%s AND status='published'", student_id),
        "earned": sum(b["earned"] for b in badges),
        "scores": scores,
    }


def _badge(name, how, link, icon, earned):
    """link: where the client does what earns it; None when it's the team's part (a win used in a post)."""
    return {"name": name, "how": how, "icon": icon, "earned": bool(earned), "link": link}


def metrics(student_id):
    """Distinct things this client has scored before, for the "what was scored" suggestions."""
    return db.col("SELECT DISTINCT metric FROM wins WHERE student_id=%s AND metric IS NOT NULL ORDER BY metric", student_id)


def purge_cancelled_before(cutoff):
    """Offboarding: wins and their files of students cancelled before the cutoff. Files first, so a crash can't orphan them."""
    blobs.delete(db.col("""SELECT f.path FROM win_files f JOIN wins w ON w.id=f.win_id JOIN students s ON s.user_id=w.student_id
        WHERE s.cancelled_on IS NOT NULL AND s.cancelled_on < %s""", cutoff))
    return db.run("""DELETE w FROM wins w JOIN students s ON s.user_id=w.student_id
        WHERE s.cancelled_on IS NOT NULL AND s.cancelled_on < %s""", cutoff)


def mark(student_id, win_id, status, post_id):
    from .posts import NotFound
    if status not in STATUS:
        raise Problem("Unknown status.")
    if post_id is not None and db.val("SELECT COUNT(*) FROM posts WHERE id=%s AND student_id=%s", post_id, student_id) == 0:
        raise Problem("That post isn't this client's.")
    n = db.run("UPDATE wins SET status=%s, post_id=%s WHERE id=%s AND student_id=%s",
               status, post_id if status == "used" else None, win_id, student_id)
    if n == 0:
        raise NotFound()
