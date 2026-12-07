"""The MCP endpoint over HTTP, then every tool against the dev seed (McpTest.java).
Needs the dev database: SEENLY_DEV=1 DB_URL=mysql://localhost:3306/seenly_py .venv/bin/pytest tests/test_mcp.py
The Java test rolled back; here the handlers commit, so the client it makes is deleted at the end."""
import datetime
import json
import random

import pytest
from fastapi.testclient import TestClient

from seenly import config, db
from seenly.main import app
from seenly.routes import mcp

AUTH = {"Authorization": "Bearer secret"}


@pytest.fixture(autouse=True)
def token(monkeypatch):
    monkeypatch.setattr(config, "BOT_TOKEN", "secret")


def test_over_http():
    c = TestClient(app)  # no `with`: skips the lifespan (migrations, jobs)
    ping = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    assert c.post("/mcp", json=ping).status_code == 404
    res = c.post("/mcp", json=ping, headers=AUTH)
    assert res.status_code == 200
    assert res.json()["result"]["tools"][0]["name"] == "list_clients"
    assert c.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=AUTH).status_code == 202


def text(tool, args):
    """A tool's result as JSON text, failing the test on a tool error."""
    res = mcp.rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}}, "Bearer secret")
    result = json.loads(res.body)["result"]
    t = result["content"][0]["text"]
    assert result["isError"] is False, f"{tool}: {t}"
    return t


def call(tool, args):
    t = text(tool, args)
    return json.loads(t) if t.startswith("{") else {}


def test_every_tool():
    for t in ["list_clients", "list_posts", "list_messages", "list_payments", "list_reviews", "list_activity", "list_enquiries"]:
        call(t, {})
        call(t, {"client_id": 3})
    call("get_client", {"client_id": 3})
    call("list_notes", {"client_id": 3})

    n = random.randrange(10**8, 10**9)
    email = f"mcp{n}@example.com"
    try:
        client = call("create_client", {"name": "Mcp Test", "email": email, "phone": f"9{n}"})["client_id"]
        call("update_client", {"client_id": client, "college": "PSG"})
        assert call("get_client", {"client_id": client})["college"] == "PSG"

        at = (datetime.datetime.now() + datetime.timedelta(days=5)).replace(microsecond=0).isoformat()
        post = call("save_post", {"client_id": client, "title": "Hi", "body": "First post", "scheduled_at": at})["post_id"]
        call("save_post", {"post_id": post, "body": "Edited"})
        assert call("get_post", {"post_id": post})["body"] == "Edited"
        call("delete_post", {"post_id": post})

        call("send_message", {"client_id": client, "body": "Hello"})
        msg = json.loads(text("list_messages", {"client_id": client}))[0]["id"]
        call("edit_message", {"message_id": msg, "body": "Hello again"})
        call("delete_message", {"message_id": msg})

        call("add_note", {"client_id": client, "body": "Prefers mornings"})
        assert len(json.loads(text("list_notes", {"client_id": client}))) == 1
    finally:
        db.run("DELETE a FROM audit_log a JOIN users u ON u.id=a.student_id WHERE u.email=%s", email)
        db.run("DELETE FROM users WHERE email=%s", email)
