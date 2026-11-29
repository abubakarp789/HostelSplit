import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from app.db.firestore_client import check_firestore_health
from app.routes.households import router as households_router

logger = logging.getLogger(__name__)

MAX_MUTATION_BYTES = 16 * 1024

app = FastAPI(title="HostelSplit API")
app.include_router(households_router)


def _apply_security_headers(response: Response, path: str) -> Response:
    """Attach consistent cache and framing headers to all responses."""
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    return response


@app.middleware("http")
async def add_security_and_size_guards(request: Request, call_next) -> Response:
    """Enforce mutation payload limits, no-store on /api/*, and safe headers."""
    if request.url.path.startswith("/api/") and request.method in {"POST", "PATCH", "PUT"}:
        raw_content_length = request.headers.get("content-length")
        if raw_content_length is not None:
            try:
                declared_length = int(raw_content_length)
            except ValueError:
                declared_length = -1
            if declared_length < 0 or declared_length > MAX_MUTATION_BYTES:
                response = JSONResponse(
                    status_code=422,
                    content={"detail": "Request payload too large."},
                )
                return _apply_security_headers(response, request.url.path)

        total = 0
        chunks: list[bytes] = []
        async for chunk in request.stream():
            total += len(chunk)
            if total > MAX_MUTATION_BYTES:
                response = JSONResponse(
                    status_code=422,
                    content={"detail": "Request payload too large."},
                )
                return _apply_security_headers(response, request.url.path)
            chunks.append(chunk)
        request._body = b"".join(chunks)

    response = await call_next(request)
    return _apply_security_headers(response, request.url.path)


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
def health(check_db: bool = True) -> dict[str, str]:
    """Verify service reachability and optionally probe Firestore."""
    if check_db:
        try:
            check_firestore_health()
        except (GoogleAPIError, GoogleAuthError, OSError) as exc:
            logger.warning("Health probe failed: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Service temporarily unavailable.",
            ) from exc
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
