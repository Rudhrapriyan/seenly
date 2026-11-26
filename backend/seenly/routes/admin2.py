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


