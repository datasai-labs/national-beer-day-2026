from __future__ import annotations

import logging
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

try:
    from fastapi.responses import ORJSONResponse
except ImportError:
    from fastapi.responses import JSONResponse as ORJSONResponse  # type: ignore[assignment]

from backend.routes import router as api_router
from backend.settings import get_settings

logger = logging.getLogger(__name__)

_FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        return response


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s  %(message)s")

    outer = FastAPI(
        title="National Beer Day Analytics",
        default_response_class=ORJSONResponse,
    )

    outer.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins.split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    outer.add_middleware(RequestIdMiddleware)

    api_app = FastAPI(default_response_class=ORJSONResponse)
    api_app.include_router(api_router)

    @api_app.exception_handler(Exception)
    async def _global_exc(request: Request, exc: Exception):
        rid = getattr(request.state, "request_id", "unknown")
        logger.exception("Unhandled API error [request_id=%s]", rid)
        return ORJSONResponse(
            status_code=500,
            content={"message": "Internal server error", "request_id": rid},
        )

    outer.mount("/api", api_app)

    index_html = _FRONTEND_DIR / "index.html"
    if index_html.exists():
        assets_dir = _FRONTEND_DIR / "assets"
        if assets_dir.exists():
            outer.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @outer.get("/{full_path:path}", response_class=HTMLResponse, include_in_schema=False)
        async def _spa_fallback(request: Request, full_path: str):
            if full_path.startswith("api/") or full_path.startswith("api"):
                return ORJSONResponse(status_code=404, content={"detail": "Not found"})
            return FileResponse(str(index_html))
    else:
        logger.info("Frontend build not found at %s — SPA fallback disabled", _FRONTEND_DIR)

    logger.info(
        "App started | catalog=%s schema=%s configured=%s env=%s",
        settings.databricks_catalog,
        settings.databricks_schema,
        settings.configured,
        settings.app_env,
    )
    return outer


app = create_app()
