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


