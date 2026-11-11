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


@r.post("/signup")
def signup(request: Request, name: str = Form(""), email: str = Form(""), phone: str = Form(""), segment: str = Form(None),
           linkedinStatus: str = Form(None), password: str = Form(""), confirm: str = Form(""), message: str = Form(""),
           referralCode: str = Form(None), website: str = Form("")):
    """Self sign-up: makes a client account with no plan and emails a verification link. The team hears about it once it's verified."""
    if website.strip():
        return go("/")  # honeypot
    name, email, message = name.strip(), email.strip().lower(), message.strip()
    error = ("Please enter your name." if not name or len(name) > 100
             else "Please enter a valid email." if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 150
             else "Message is too long." if len(message) > 3000 else password_problem(password, confirm))
    uid, attempt = 0, 0
    while error is None:
        try:
            uid = payments.create_student(name, email, phone, None, None, None, referralCode, _profile(segment, linkedinStatus))
            break
        except Problem as e:
            error = str(e)
        except pymysql.err.IntegrityError as e:
            if e.args[0] != 1062:
                raise
            # An earlier self sign-up with this email that was never verified (and never paid) is dropped and made fresh,
            # so whoever made it, maybe not the email's owner, keeps nothing: not the password, phone or referral.
            dropped = attempt == 0 and db.run("""
                DELETE u FROM users u JOIN students s ON s.user_id=u.id
                WHERE u.email=%s AND u.email_verified_at IS NULL AND s.self_signup
                AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.student_id=u.id)""", email) > 0
            if not dropped:
                error = "An account with that email or phone already exists. Log in instead."
        attempt += 1
    if error:
        raise Problem(error)
    db.run("UPDATE users SET password_hash=%s WHERE id=%s", hash_password(password), uid)
    visitor = request.cookies.get(visits.COOKIE)
    db.run("UPDATE students SET self_signup=TRUE, signup_message=%s, visitor=%s WHERE user_id=%s",
           message or None, visitor if visits.valid(visitor) else None, uid)
    mailer.verify_email(uid)
    return go("/signup?sent")


@r.get("/forgot-password")
def forgotForm():
    return {}


@r.post("/forgot-password")
def forgot(email: str = Form("")):
    """Same answer whether or not the email exists, so the form can't be used to find accounts."""
    uid = db.val("SELECT id FROM users WHERE email=%s AND active", email.strip().lower())
    if uid:
        mailer.reset_password(uid)
    return go("/forgot-password?sent")


def valid_token(token):
    return db.val("SELECT user_id FROM invite_tokens WHERE token=%s AND used_at IS NULL AND expires_at > %s", token, datetime.datetime.now())


def password_problem(password, confirm):
    if len(password) < 8:
        return "Use at least 8 characters."
    if len(password) > 72:
        return "That's too long (72 characters max)."
    if password != confirm:
        return "The two passwords don't match."
    return None


@r.get("/set-password")
def setPasswordForm(token: str = ""):
    return dict(token=token, valid=valid_token(token) is not None)


@r.post("/set-password")
def setPassword(token: str = Form(""), password: str = Form(""), confirm: str = Form("")):
    with db.tx():
        uid = valid_token(token)
        if uid is None:
            return go(f"/set-password?token={quote(token)}")  # the page now shows the link as expired
        error = password_problem(password, confirm)
        if error:
            raise Problem(error)
        db.run("UPDATE users SET password_hash=%s WHERE id=%s", hash_password(password), uid)
        verified(uid)  # the link came by email, so this proves the address too
    return go("/login?set")


@r.get("/verify-email")
def verifyEmailForm(token: str = ""):
    """Opening the link only shows a form: mail scanners prefetch links, and the click alone can't tell who signed up."""
    return dict(token=token, valid=valid_token(token) is not None)


@r.post("/verify-email")
def verifyEmail(token: str = Form(""), password: str = Form("")):
    """Verified only with the password chosen at sign-up, so a stranger who signed up with this email can't get it confirmed for them."""
    with db.tx():
        uid = valid_token(token)
        if uid is None:
            return go(f"/verify-email?token={quote(token)}")
        if not check_password(password, db.val("SELECT password_hash FROM users WHERE id=%s", uid)):
            raise Problem("That's not the password you signed up with. Forgot it? Use \"Forgot password\" to set a new one.")
        verified(uid)
    return go("/login?verified")


def verified(user_id):
    """Marks the email verified and burns the user's open links. A self sign-up's first verification is when the team hears about them."""
    now = datetime.datetime.now()
    db.run("UPDATE invite_tokens SET used_at=%s WHERE user_id=%s AND used_at IS NULL", now, user_id)
    if not db.run("UPDATE users SET email_verified_at=%s WHERE id=%s AND email_verified_at IS NULL", now, user_id):
        return
    s = db.row("SELECT u.name, u.email, u.phone, s.signup_message FROM users u JOIN students s ON s.user_id=u.id WHERE u.id=%s AND s.self_signup",
               user_id)
    if not s:
        return
    whatsapp.to_admin(f"New Seenly sign-up: {s['name']} ({s['phone']}, {s['email']})")
    if s["signup_message"] is not None:
        from .portal import reach_out  # PortalController.reachOut
        reach_out(user_id, s["signup_message"])
        db.run("UPDATE students SET signup_message=NULL WHERE user_id=%s", user_id)
    else:
        mailer.notify_admins("signup", f"New sign-up: {s['name']}", f"New sign-up: {s['name']} ({s['email']})", f"/admin/students/{user_id}")


# ---------- LinkedIn connect link ----------

def connect_row(token):
    if not re.fullmatch(r"[0-9a-f]{32}", token):
        return None
    return db.row("""
        SELECT a.connect_url, a.linkedin_status, u.name FROM publishing_accounts a JOIN users u ON u.id=a.student_id
        WHERE a.connect_token=%s AND a.connect_expires_at > %s AND u.active LIMIT 1""", token, datetime.datetime.now())


@r.get("/connect/{token}")
def connect(token: str):
    """Seenly-branded LinkedIn connect page. The provider's URL is never shown; /go forwards to it."""
    a = connect_row(token)
    if not a:
        return dict(valid=False)
    return dict(valid=True, firstName=a["name"].split()[0], token=token, connected=a["linkedin_status"] == "connected")


@raw.get("/connect/{token}/go")
def connectGo(token: str):
    a = connect_row(token)
    if not a:
        return RedirectResponse(f"/connect/{token}", 302)
    db.run("UPDATE publishing_accounts SET connect_opened_at=COALESCE(connect_opened_at, %s) WHERE connect_token=%s", datetime.datetime.now(), token)
    return RedirectResponse(a["connect_url"], 302)


# ---------- the bell and web push ----------

@r.get("/notifications")
def notifications(u=Depends(me)):
    return dict(items=db.rows("SELECT * FROM notifications WHERE user_id=%s ORDER BY id DESC LIMIT 100", u["id"]))


@r.post("/notifications/push")
def subscribePush(sub: dict, u=Depends(me)):
    """The browser's push subscription (from PushManager.subscribe) for the logged-in user."""
    keys = sub.get("keys")
    if not isinstance(keys, dict):
        raise Problem("Bad push subscription.")
    push.subscribe(u["id"], sub.get("endpoint"), keys.get("p256dh"), keys.get("auth"))
    return Response(status_code=204)


@r.post("/notifications/push/remove")
def removePush(sub: dict, u=Depends(me)):
    push.unsubscribe(u["id"], str(sub.get("endpoint")))
    return Response(status_code=204)


@r.post("/notifications/push/test")
def testPush(u=Depends(me)):
    """"Send me a test notification" on the setup page. No bell row, no email: it's only to check this device."""
    return dict(devices=push.send(u["id"], "Sync", "Notifications are on. You'll hear from us here when there's something for you. 🎉",
                                  "/notifications/setup"))


@r.get("/notifications/setup")
def notificationSetup(u=Depends(me)):
    """Install, notification permission and a test, per device. Also the first screen of the installed app."""
    return {}


@r.get("/start")
def start(u=Depends(me_or_none)):
    """Where the installed app opens (manifest start_url): the right home for whoever is logged in."""
    return dict(redirect="/login" if not u else "/app" if u["role"] == "student" else "/admin")


@r.post("/notifications/read")
def readAll(u=Depends(me)):
    db.run("UPDATE notifications SET read_at=%s WHERE user_id=%s AND read_at IS NULL", datetime.datetime.now(), u["id"])
    return go("/notifications")
