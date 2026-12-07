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


