"""Sign-up, password links, email verification, the LinkedIn connect page and the notification bell (AccountController.java).
Login and logout are in session.py."""
from urllib.parse import quote
import datetime
import re

import pymysql
from fastapi import APIRouter, Cookie, Depends, Form, Request
from fastapi.responses import RedirectResponse, Response

from .. import db, mailer, payments, push, visits, whatsapp
from ..web import Problem, check_password, go, hash_password, me, me_or_none

r = APIRouter()
raw = APIRouter()


@r.get("/signup")
def signupForm(u=Depends(me_or_none), seenly_ref: str | None = Cookie(None)):
    if u:
        return dict(redirect="/")
    return dict(form=dict(segment="student", referralCode=seenly_ref or ""))


def _profile(segment, linkedin_status):
    # Payments.Profile(segment, company, jobTitle, experience, linkedinStatus, linkedinUrl), positional like the Java record.
    return payments.Profile(segment, None, None, None, linkedin_status, None)


