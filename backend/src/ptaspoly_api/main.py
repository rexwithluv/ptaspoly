"""FastAPI application factory."""

from __future__ import annotations

import logging
import re
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .logs import request_id, setup_logging
from .routers import access as access_requests
from .routers import (
    admin,
    auth,
    feedback,
    friends,
    games,
    health,
    invitations,
    legal,
    me,
    public,
    push,
    reports,
    soundtrack,
    stream,
    users,
)
from .security import csrf_problem
from .settings import get_settings

SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


REQUEST_ID_RE = re.compile(r"[A-Za-z0-9._-]{8,64}")


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_format)
    prefix = settings.api_prefix
    app = FastAPI(
        title=f"{settings.app_name} API",
        # the interactive API docs only on a local stack: in production they just list every route
        openapi_url=f"{prefix}/openapi.json" if settings.test_mode_allowed else None,
        docs_url=f"{prefix}/docs" if settings.test_mode_allowed else None,
        redoc_url=None,
    )

    access = logging.getLogger("ptaspoly.access")
    quiet_paths = {"/healthz", "/readyz", f"{prefix}/healthz", f"{prefix}/readyz"}

    @app.middleware("http")
    async def request_log_middleware(request: Request, call_next):
        """One log line per request (method, path, status, duration) tagged with a request id."""
        incoming = request.headers.get("x-request-id", "")
        rid = incoming if REQUEST_ID_RE.fullmatch(incoming) else uuid.uuid4().hex[:16]
        token = request_id.set(rid)
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            if request.url.path not in quiet_paths:
                level = logging.WARNING if status >= 500 else logging.INFO
                access.log(level, "%s %s %s", request.method, request.url.path, status, extra={
                    "method": request.method, "path": request.url.path, "status": status,
                    "ms": round((time.perf_counter() - started) * 1000, 1),
                })
            request_id.reset(token)

    @app.middleware("http")
    async def security_middleware(request: Request, call_next):
        problem = csrf_problem(request)
        if problem:
            response = JSONResponse({"detail": {"code": problem}}, status_code=403)
        else:
            response = await call_next(request)
        for key, value in SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        return response

    for module in (auth, access_requests, me, users, friends, reports, feedback, invitations, push, games, stream, legal, health,
                   admin, public, soundtrack):
        app.include_router(module.router, prefix=prefix)
    app.include_router(legal.help_router, prefix=prefix)
    if settings.test_mode:
        # e2e helpers (scripted dice, game set-up): only ever on a localhost stack
        if not settings.test_mode_allowed:
            raise RuntimeError("PTASPOLY_TEST_MODE is only allowed when PTASPOLY_PUBLIC_URL is localhost")
        from . import deps
        from .routers import testing

        app.include_router(testing.router, prefix=prefix)
        app.dependency_overrides[deps.get_dice] = lambda: testing.dice
        logging.getLogger("ptaspoly").warning("TEST MODE: scripted dice and /test endpoints are enabled")
    # unprefixed probes for Kubernetes
    app.include_router(health.router)
    return app


app = create_app()
