"""FastAPI application factory."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .routers import auth, games, health, invitations, legal, me, push, stream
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


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    prefix = settings.api_prefix
    app = FastAPI(
        title=f"{settings.app_name} API",
        openapi_url=f"{prefix}/openapi.json",
        docs_url=f"{prefix}/docs",
        redoc_url=None,
    )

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

    for module in (auth, me, invitations, push, games, stream, legal, health):
        app.include_router(module.router, prefix=prefix)
    app.include_router(legal.help_router, prefix=prefix)
    # unprefixed probes for Kubernetes
    app.include_router(health.router)
    return app


app = create_app()
