"""Minimal FastAPI application factory for ZZGate."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from zzgate import __version__
from zzgate.api.auth import auth_exception_handler
from zzgate.api.middleware import RequestIdMiddleware
from zzgate.api.v1 import api_v1_router


def create_app() -> FastAPI:
    """Build the gateway app with /api/v1 routes and request_id middleware."""
    app = FastAPI(
        title="ZZGate",
        description="泽众智管 AI 数据网关",
        version=__version__,
    )
    app.add_middleware(RequestIdMiddleware)
    app.add_exception_handler(HTTPException, auth_exception_handler)
    app.include_router(api_v1_router)
    return app
