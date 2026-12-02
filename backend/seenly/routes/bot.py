"""For scripts/rewrite.py on the founder's laptop (BotController.java): it fetches posts with changes requested, has
Claude Code rewrite them, and sends the new text back. Off (404) unless SEENLY_BOT_TOKEN is set; every call needs that token.
Mounted at /bot (not under /api), so the script's URLs are unchanged."""
import hmac

from fastapi import APIRouter, Form, Header

from .. import config, db, posts
from ..web import Problem

r = APIRouter()


def check(auth):
    """Shared with mcp.py."""
    given = auth.removeprefix("Bearer ")
    if not config.BOT_TOKEN or not hmac.compare_digest(config.BOT_TOKEN.encode(), given.encode()):
        raise posts.NotFound()


@r.get("/rewrites")
def queue(authorization: str = Header("")):
    check(authorization)
    return posts.rewrite_queue()


