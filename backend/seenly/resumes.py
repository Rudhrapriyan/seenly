"""A client's resume: one file, replaced on each upload (Resumes.java). Kept in blobs (private), served only through checked routes."""
import io
import logging
import re
import uuid
import zipfile
from datetime import date, datetime

from . import blobs, db
from .web import Problem

log = logging.getLogger(__name__)

TYPES = {"application/pdf": ".pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx"}
MISSING = "The resume file is missing on the server (uploaded before files were kept in the database). Upload it again."


def problem(f):
    """What's wrong with the file (an UploadFile), or None. The first bytes have to agree with the claimed type."""
    if f is None or isinstance(f, str) or blobs.size(f) == 0:
        return "Pick a file to upload."
    t = str(f.content_type)
    if t not in TYPES:
        return "Upload your resume as a PDF or Word (.docx) file."
    if blobs.size(f) > 5 * 1024 * 1024:
        return "Your resume is over 5 MB."
    try:
        f.file.seek(0)
        head = f.file.read(4)
        f.file.seek(0)
    except OSError:
        return "The file couldn't be read. Try again."
    return None if head.startswith(b"%PDF" if t == "application/pdf" else b"PK") else "That file doesn't look like a PDF or Word file."


def set_updated_on(student_id, on):
    """When the client last changed the resume: not in the future, not before 1990."""
    if on is not None and (on > date.today() or on.year < 1990):
        raise Problem("Please enter a real date for when you last updated your resume.")
    db.run("UPDATE students SET resume_updated_on=%s WHERE user_id=%s", on, student_id)


def save(student_id, f):
    p = problem(f)
    if p is not None:
        raise Problem(p)
    name = str(uuid.uuid4()) + TYPES[f.content_type]
    blobs.put(name, f.content_type, False, f)
    original = f.filename if f.filename and f.filename.strip() else "resume" + TYPES[f.content_type]
    old = db.val("SELECT resume_path FROM students WHERE user_id=%s", student_id)
    db.run("UPDATE students SET resume_path=%s, resume_name=%s, resume_at=%s WHERE user_id=%s",
           name, original[:150], datetime.now(), student_id)
    if old is not None:
        blobs.delete([old])


def remove(student_id):
    old = db.val("SELECT resume_path FROM students WHERE user_id=%s", student_id)
    db.run("UPDATE students SET resume_path=NULL, resume_name=NULL, resume_at=NULL, resume_text=NULL, resume_updated_on=NULL WHERE user_id=%s",
           student_id)
    if old is not None:
        blobs.delete([old])


def purge_cancelled_before(cutoff):
    """Offboarding: resumes of clients cancelled before the cutoff. File first, then the row."""
    for sid in db.col("SELECT user_id FROM students WHERE cancelled_on < %s AND resume_path IS NOT NULL", cutoff):
        remove(sid)


def text(student_id):
    """The resume's plain text, for the team to read and correct. PDF through pypdf; a .docx is a zip, its words are in word/document.xml."""
    if missing(student_id):
        raise Problem(MISSING)
    f = file(student_id)
    data = f["data"]
    if f["content_type"] == "application/pdf":
        try:
            from pypdf import PdfReader
            out = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        except Exception as e:
            log.warning("Resume text extraction failed for student %s: %s", student_id, e)
            raise Problem("Couldn't read text from this PDF. If it's a scanned image, type the text in instead.") from e
    else:
        try:
            xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode("utf-8", "replace")
        except (KeyError, zipfile.BadZipFile) as e:
            raise Problem("Couldn't read text from this Word file.") from e
        out = re.sub(r"<[^>]+>", "", xml.replace("</w:p>", "\n").replace("<w:tab/>", "\t"))
        out = out.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", "\"").replace("&apos;", "'").replace("&amp;", "&")
    out = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", out)).strip()
    if not out:
        raise Problem("No text found in the resume. If it's a scanned image, type the text in instead.")
    return out[:50_000]


def missing(student_id):
    """A resume is on record but its file is gone: uploaded while files were still on the (wiped) disk."""
    p = db.val("SELECT resume_path FROM students WHERE user_id=%s", student_id)
    return p is not None and not blobs.exists(p)


def file(student_id):
    """The file as the serve route wants it: name, content_type, data."""
    from .posts import NotFound
    r = db.row("SELECT resume_path, resume_name FROM students WHERE user_id=%s AND resume_path IS NOT NULL", student_id)
    if r is None:
        raise NotFound()
    path = r["resume_path"]
    return {"name": r["resume_name"], "data": blobs.data(path),
            "content_type": "application/pdf" if path.endswith(".pdf") else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def links(student_id):
    """Addresses behind the resume's clickable words, which the plain text doesn't hold. Empty if they can't be read."""
    f = file(student_id)
    try:
        if f["content_type"] == "application/pdf":
            from pypdf import PdfReader
            out = []
            for page in PdfReader(io.BytesIO(f["data"])).pages:
                for ref in page.get("/Annots") or []:
                    action = ref.get_object().get("/A")
                    if action is not None and action.get_object().get("/URI"):
                        out.append(str(action.get_object()["/URI"]))
            return "\n".join(out)
        return zipfile.ZipFile(io.BytesIO(f["data"])).read("word/_rels/document.xml.rels").decode("utf-8", "replace")
    except Exception as e:
        log.warning("Resume link extraction failed for student %s: %s", student_id, e)
        return ""
