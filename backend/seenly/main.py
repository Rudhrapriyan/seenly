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


@app.middleware("http")
async def csrf(request: Request, call_next):
    # SameSite=lax cookies + a custom header a cross-site form can't send. /t is an anonymous view beacon that changes nothing.
    if request.method == "POST" and request.url.path.startswith("/api/") and request.url.path != "/api/t" \
            and request.headers.get("x-requested-with") != "sync":
        return JSONResponse({"error": "Please reload the page and try again."}, 403)
    return await call_next(request)


app.add_middleware(SessionMiddleware, secret_key=hashlib.sha256(("session:" + (config.ENC_KEY or "dev")).encode()).hexdigest(),
                   session_cookie="SESSION", max_age=12 * 3600, same_site="lax", https_only=config.BASE_URL.startswith("https"))
app.add_middleware(Guard)

for name, prefix in ROUTERS:
    try:
        mod = importlib.import_module(f".routes.{name}", __package__)
    except ModuleNotFoundError as e:
        if e.name != f"{__package__}.routes.{name}":
            raise
        continue
    app.include_router(mod.r, prefix=prefix)
    if hasattr(mod, "raw"):  # non-JSON paths at their Java URLs: /r/CODE, robots.txt, sitemap.xml, file downloads
        app.include_router(mod.raw)


@app.get("/healthz", response_class=PlainTextResponse)
def healthz():
    return "ok"


@app.get("/uploads/{name}")
def uploads(name: str):
    """Public files only (post images the posting provider fetches); private ones go through checked routes."""
    from . import blobs
    return blobs.public_file(name)


@app.api_route("/api/{rest:path}", methods=["GET", "POST"])
def api_404(rest: str):
    return JSONResponse({"error": "Not found"}, 404)


@app.get("/{rest:path}")
def spa(rest: str):
    """Built files as they are, the React app for every page path."""
    f = (DIST / rest).resolve()
    if rest and f.is_file() and DIST in f.parents:
        cache = "public, max-age=604800" if rest.startswith(("assets/", "fonts/", "img/")) else "no-cache"
        return FileResponse(f, headers={"Cache-Control": cache})
    if not (DIST / "index.html").exists():
        return PlainTextResponse("Frontend not built: cd frontend && npm run build (or use npm run dev on :5173)", 503)
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
