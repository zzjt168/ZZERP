"""GET /api/v1/health — unauthenticated liveness/readiness sample."""

from __future__ import annotations

from fastapi import APIRouter, Request

from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.health import build_health

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request) -> dict:
    """Return unified envelope with status / version / checks.

    Auth: none (ops / intranet probe). Does not expose secret values.
    """
    payload = build_health()
    return ok_response(
        request_id=get_request_id(request),
        data=payload.model_dump(),
    )
