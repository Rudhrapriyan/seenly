"""The activity log (Activity.java). Every POST by anyone, every login and every automatic action lands here.
Fields whose name matches SECRET are dropped before logging."""
import re

from . import db

SECRET = re.compile(r"(?i).*(password|confirm|current|apikey|token|_csrf|secret).*")

LABELS = {
    "login": "Logged in", "loginFailed": "Failed login attempt",
    "approve": "Approved a post", "changes": "Asked for changes", "comment": "Sent a message",
    "saveOnboarding": "Updated their onboarding answers", "saveProfile": "Updated their profile", "removeLinkedinLogin": "Removed their saved LinkedIn login",
    "password": "Changed their password", "autoApprove": "Changed auto-posting",
    "recordPayment": "Recorded a payment", "refund": "Refunded a payment", "editPayment": "Edited a payment",
    "savePost": "Saved a post", "send": "Sent a post for approval", "retry": "Retried scheduling",
    "approveForStudent": "Approved a post for the student", "deletePost": "Deleted a draft",
    "studentNote": "Added a note", "updateStudent": "Edited details", "convert": "Converted from an enquiry",
    "cancel": "Cancelled the student", "invite": "Sent a login invite", "studentAutoApprove": "Changed auto-posting",
    "setKey": "Saved the posting key", "connectLink": "Made a LinkedIn connect link",
    "refresh": "Checked the LinkedIn connection", "markGiven": "Marked a referral reward given",
    "createStudent": "Added the student", "reachOut": "Sent the team a message", "shareWin": "Shared a win", "markWin": "Marked a win",
    "deleteChange": "Removed a profile change entry", "clearChanges": "Cleared profile change history", "rewrite": "Claude rewrote the post from the remarks",
    "sendMessage": "Sent a chat message", "reply": "Replied in the chat", "broadcast": "Sent a message to many clients",
    "review": "Wrote a review of Sync", "saveReview": "Edited a review",
    "schedule": "Scheduled a message to many clients", "unschedule": "Deleted a scheduled message",
    "birthdayMessage": "Changed the birthday wish",
    "subscribePush": "Turned on notifications on a device", "removePush": "Turned off notifications on a device",
    "testPush": "Sent themselves a test notification",
}

# Chat actions: the messages table already holds them, so they aren't copied into audit_log.
NOT_LOGGED = {"sendMessage", "reply", "markUnread"}
# Admins' own actions aren't shown in activity logs; failed logins on their account still are.
NOT_ADMIN = "(u.role IS NULL OR u.role <> 'admin' OR a.action = 'loginFailed')"


def label(action):
    return LABELS.get(action) or re.sub(r"([a-z])([A-Z])", r"\1 \2", action).lower()


def truncate(s, n):
    return s if len(s) <= n else s[:n] + "…"


def log(actor_id, student_id, action, entity, entity_id=None, detail=None, ip=None):
    db.run("INSERT INTO audit_log (user_id, action, entity, entity_id, student_id, detail, ip) VALUES (%s,%s,%s,%s,%s,%s,%s)",
           actor_id, action, entity, entity_id, student_id, truncate(detail, 4000) if detail and detail.strip() else None, ip)


def describe(params):
    """{name: [values]} as "name=value; ...", secrets removed, long values cut."""
    return "; ".join(f"{k}={truncate(' '.join(','.join(v).split()), 300)}" for k, v in params.items()
                     if v is not None and not SECRET.match(k))


def recent(user=None):
    """The Activity page: everyone's actions except admins', newest first, optionally one person's."""
    # ponytail: UNION sorted by created_at scans both tables; add an index on created_at if this page gets slow.
    out = db.rows(f"""
        SELECT a.*, u.name, su.name student FROM (
          SELECT id, user_id, action, entity, entity_id, student_id, detail, ip, created_at FROM audit_log
            WHERE action NOT IN ('sendMessage','reply','markUnread')
          UNION ALL
          SELECT id, IF(from_client, student_id, sender_id), IF(from_client, 'sendMessage', 'reply'), 'messages', id, student_id,
            LEFT(body, 300), NULL, created_at FROM messages WHERE batch_id IS NULL
        ) a LEFT JOIN users u ON u.id=a.user_id LEFT JOIN users su ON su.id=a.student_id
        WHERE (%s IS NULL OR a.user_id=%s) AND {NOT_ADMIN}
        ORDER BY a.created_at DESC, a.id DESC LIMIT 500""", user, user)
    for r in out:
        r["label"] = label(r["action"])
    return out


def for_student(student_id, skip, offset, limit):
    """One page of a student's log, newest first, leaving out the given actions in SQL so they don't use up the page."""
    out = db.rows(f"""SELECT a.*, u.name actor, u.role actor_role FROM audit_log a LEFT JOIN users u ON u.id=a.user_id
        WHERE a.student_id=%s AND a.action NOT IN %s AND {NOT_ADMIN}
        ORDER BY a.id DESC LIMIT %s OFFSET %s""", student_id, tuple(skip) or ("",), limit, offset)
    for r in out:
        r["label"] = label(r["action"])
    return out
