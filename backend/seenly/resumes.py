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


