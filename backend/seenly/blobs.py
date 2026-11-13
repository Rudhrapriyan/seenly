"""Uploaded files, kept in the database: the host's disk is wiped on every deploy (Blobs.java).
Only public files (post images, which the posting provider fetches) are served at /uploads;
resumes and win files go out only through their checked routes."""
from fastapi import Response

from . import db
from .web import Problem

MAX = 5 * 1024 * 1024  # TiDB rejects a row much over 6 MB.


def read(f):
    """All bytes of an UploadFile, from the start (it may have been peeked at)."""
    f.file.seek(0)
    data = f.file.read()
    f.file.seek(0)
    return data


def size(f):
    f.file.seek(0, 2)
    n = f.file.tell()
    f.file.seek(0)
    return n


def put(name, content_type, is_public, f):
    if size(f) > MAX:
        raise Problem(f"{f.filename} is over 5 MB.")
    db.run("INSERT INTO files (name, content_type, is_public, data) VALUES (%s,%s,%s,%s)", name, content_type, is_public, read(f))


def data(name):
    """The file's bytes, or NotFound."""
    from .posts import NotFound
    r = db.row("SELECT data FROM files WHERE name=%s", name)
    if r is None:
        raise NotFound()
    return r["data"]


def exists(name):
    return db.val("SELECT COUNT(*) FROM files WHERE name=%s", name) > 0


def delete(names):
    if names:
        db.run("DELETE FROM files WHERE name IN %s", tuple(names))


def public_file(name):
    """GET /uploads/{name} (mount on a raw router)."""
    from .posts import NotFound
    f = db.row("SELECT content_type, data FROM files WHERE name=%s AND is_public", name)
    if f is None:
        raise NotFound()
    # names are random and never reused
    return Response(f["data"], media_type=f["content_type"], headers={"Cache-Control": "public, max-age=31536000, immutable"})
