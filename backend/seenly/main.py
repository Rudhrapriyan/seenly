"""The app: JSON API under /api (same paths as the Java app's pages), the built React app for everything else.
Run: uvicorn seenly.main:app --port 8091   (SEENLY_DEV=1 adds the dev seed data and the dev encryption key)"""
import contextlib
import hashlib
import importlib
import importlib.util
import pathlib

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.middleware.sessions import SessionMiddleware

from . import config, migrate
from .web import Guard, install_errors

DIST = pathlib.Path(__file__).resolve().parents[2] / "frontend" / "dist"

# (module, prefix). Bot and MCP keep their Java paths: scripts/rewrite.py and MCP clients call /bot/... and /mcp.
ROUTERS = [("session", "/api"), ("public", "/api"), ("account", "/api"), ("portal", "/api/app"), ("admin", "/api/admin"), ("admin2", "/api/admin"),
           ("bot", "/bot"), ("mcp", "")]


@contextlib.asynccontextmanager
async def lifespan(app):
    migrate.migrate()
    if importlib.util.find_spec(f"{__package__}.jobs"):
        importlib.import_module(f"{__package__}.jobs").start()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
install_errors(app)


