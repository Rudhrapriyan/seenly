"""The posting provider's REST API (Publora, docs.publora.com). Every provider detail lives here (Publora.java).
Its name must never reach a student: messages raised from here say "provider" and are shown to admin only.

Two ways to authenticate an account (a dict like Java's record Account(userId, apiKey)):
 - workspace: one Seenly workspace key + x-publora-user-id of the student's managed user (needs Workspace access)
 - personal: the student account's own API key, pasted by admin
Connection(linkedinId, status) is a dict too: linkedinId copied verbatim, status connected, expired or not_connected."""
from datetime import timezone

import httpx

from . import config

# Timeouts: a hung provider must not hang the client's Approve tap or the scheduler thread forever.
_http = httpx.Client(base_url=config.PUBLORA_URL, timeout=httpx.Timeout(30, connect=10))


def Account(user_id, api_key):  # noqa: N802 - Java record name
    """user_id set = workspace mode; otherwise api_key is the account's personal key."""
    return {"userId": user_id, "apiKey": api_key}


def Connection(linkedin_id, status):  # noqa: N802
    return {"linkedinId": linkedin_id, "status": status}


def workspace():
    return bool(config.PUBLORA_WORKSPACE_KEY.strip())


def _ws():
    return {"x-publora-key": config.PUBLORA_WORKSPACE_KEY}


def create_user(email, display_name):
    """Workspace only: creates the managed user for a Seenly-owned email. Returns its user id."""
    res = _call("POST", "/workspace/users", _ws(), {"username": email, "displayName": display_name})
    return _text((res.get("user") or {}).get("_id"))


def connect_url(user_id):
    """Workspace only: a link the student opens on their own phone to connect LinkedIn."""
    return _text(_call("POST", f"/workspace/users/{user_id}/connection-url", _ws(), {"expiresInDays": 7, "rotate": True}).get("url"))


def detach(user_id):
    """Workspace only: detaches the managed user. The provider API has no call to remove a single LinkedIn connection."""
    _call("DELETE", f"/workspace/users/{user_id}", _ws())


def linkedin(a):
    res = _call("GET", "/platform-connections", _auth(a))
    expired = None
    for c in res.get("connections") or []:
        cid = _text(c.get("platformId"))
        if not cid.startswith("linkedin-"):
            continue
        ok = _text(c.get("connectionStatus")) != "reconnect_required" and _text(c.get("tokenStatus")) != "expired"
        if ok:
            return Connection(cid, "connected")
        expired = cid
    return Connection(expired, "expired") if expired is not None else Connection(None, "not_connected")


def schedule(a, linkedin_id, content, at, media_url):
    """Schedules a post at `at` (an aware datetime). Returns the provider's postGroupId."""
    body = {"content": content, "platforms": [linkedin_id],
            "scheduledTime": at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}  # Java Instant.toString
    if media_url is not None:
        body["mediaUrls"] = [media_url]
    res = _call("POST", "/create-post", _auth(a), body)
    gid = _text(res.get("postGroupId"))
    if not gid:
        raise RuntimeError(f"Provider returned no post id: {res}")
    return gid


def delete(a, post_group_id):
    """Removes a scheduled post so it never goes out."""
    _call("DELETE", f"/delete-post/{post_group_id}", _auth(a))


def status(a, post_group_id):
    """"scheduled", "published", or "failed:<reason>"."""
    res = _call("GET", f"/get-post/{post_group_id}", _auth(a))
    posts = res["posts"] if "posts" in res else (res.get("data") or {}).get("posts")
    statuses = []
    for p in posts if isinstance(posts, list) else []:
        s = _text(p.get("status"))
        if s == "failed":
            e = p.get("error") if isinstance(p.get("error"), dict) else {}
            return "failed:" + _text(e.get("message"), "Provider reported a failure") + (f" ({_text(e['code'])})" if "code" in e else "")
        statuses.append(s)
    return "published" if statuses and all(s == "published" for s in statuses) else "scheduled"


def _text(v, default=""):
    """Jackson's asText: missing/null → default, other values as text."""
    if v is None:
        return default
    if isinstance(v, bool):
        return "true" if v else "false"
    return v if isinstance(v, str) else str(v)


def _auth(a):
    if a["userId"] is not None:
        return {"x-publora-key": config.PUBLORA_WORKSPACE_KEY, "x-publora-user-id": a["userId"]}
    return {"x-publora-key": a["apiKey"]}


def _call(method, path, headers, body=None):
    r = _http.request(method, path, headers=headers, json=body)
    if r.status_code >= 400:
        msg = r.text
        try:
            err = r.json()
            if isinstance(err, dict):
                e = err.get("error")
                if isinstance(e, str):
                    msg = e
                elif isinstance(e, dict) and e.get("message") is not None:
                    msg = _text(e["message"])
                if "code" in err:
                    msg += f" ({_text(err['code'])})"
        except ValueError:
            pass  # body was not JSON; keep it raw
        raise RuntimeError(f"Provider error {r.status_code}: {msg}")
    try:
        res = r.json() if r.content else {}
    except ValueError:
        res = {}
    return res if isinstance(res, dict) else {}
