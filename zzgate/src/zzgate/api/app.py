"""FastAPI application factory for ZZGate API gateway."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from zzgate import __version__
from zzgate.adapters.base import BaseAdapter
from zzgate.api.auth import auth_exception_handler
from zzgate.api.idempotency import IdempotencyStore
from zzgate.api.middleware import AuditIdempotencyMiddleware, RequestIdMiddleware
from zzgate.api.v1 import api_v1_router
from zzgate.api.v1.zzcore import router as zzcore_router
from zzgate.repo.udm_store import MemoryUdmStore
from zzgate.services.audit import get_audit_sink


# Global store instance for in-memory data persistence
global_udm_store = MemoryUdmStore()


def create_app(
    *,
    idempotency_store: IdempotencyStore | None = None,
) -> FastAPI:
    """Build the gateway app with /api/v1, HMAC deps, rate limit, audit."""
    app = FastAPI(
        title="ZZGate",
        description="泽众智管 AI 数据网关",
        version=__version__,
    )
    store = idempotency_store or IdempotencyStore()
    app.state.idempotency_store = store
    app.state.audit_sink = get_audit_sink()
    app.state.global_udm_store = global_udm_store
    
    # Set global UDM store for in-memory persistence
    from zzgate.services.direct_conn import set_global_udm_store
    set_global_udm_store(global_udm_store)

    # Last added = outermost. RequestId outer; audit/idempotency inside it.
    app.add_middleware(AuditIdempotencyMiddleware, idempotency_store=store)
    app.add_middleware(RequestIdMiddleware)
    app.add_exception_handler(HTTPException, auth_exception_handler)
    # Include ZZCore router first to ensure priority matching
    app.include_router(zzcore_router)
    app.include_router(api_v1_router)
    return app


# Create default app instance for uvicorn
app = create_app()
