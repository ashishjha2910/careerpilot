from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, request_id_var

settings = get_settings()
configure_logging(settings.log_level, settings.log_json)
logger = logging.getLogger("jobpilot.http")

app = FastAPI(
    title="CareerPilot API",
    version=__version__,
    description="Career goals, learning roadmaps, skill gaps, and the JobPilot AI job-search module. "
    "CareerPilot never submits applications or sends email on your behalf.",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", settings.csrf_header_name, "X-Request-ID"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    incoming = request.headers.get("x-request-id", "")
    rid = incoming if incoming and len(incoming) <= 64 and incoming.replace("-", "").isalnum() else uuid.uuid4().hex
    token = request_id_var.set(rid)
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        request_id_var.reset(token)
        raise  # handled (logged + generic 500) by the registered exception handler
    duration_ms = round((time.perf_counter() - started) * 1000, 1)
    response.headers["X-Request-ID"] = rid
    # Conservative security headers for API responses.
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.url.path.startswith("/api/v1"):
        response.headers.setdefault("Cache-Control", "no-store")
    logger.info("request", extra={"method": request.method, "path": request.url.path,
                                  "status": response.status_code, "duration_ms": duration_ms})
    request_id_var.reset(token)
    return response


register_exception_handlers(app)
app.include_router(api_router)
