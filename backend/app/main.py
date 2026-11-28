import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.routes.households import router as households_router

app = FastAPI(title="HostelSplit API")
app.include_router(households_router)


@app.middleware("http")
async def add_api_cache_headers(request: Request, call_next) -> Response:
    """Prevent caching on /api/* responses and restrict referrer leakage."""
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


def _resolve_static_dir() -> Path | None:
    """Locate built Vite static assets in container or local dev."""
    env_dir = os.getenv("STATIC_DIR")
    candidates = [
        Path(env_dir) if env_dir else None,
        Path("/app/static"),
        Path(__file__).resolve().parents[2] / "frontend" / "dist",
    ]
    for path in candidates:
        if path and path.is_dir() and (path / "index.html").is_file():
            return path
    return None


@app.get("/api/health")
def health() -> dict[str, str]:
    """Return generic liveness status without exposing credentials."""
    return {"status": "ok"}


static_dir = _resolve_static_dir()
if static_dir is not None:
    assets_dir = static_dir / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str) -> FileResponse:
        """Serve exact static files or SPA index.html for client routes."""
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (static_dir / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(static_dir.resolve()):
            return FileResponse(candidate)
        return FileResponse(static_dir / "index.html")
