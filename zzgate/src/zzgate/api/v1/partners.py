"""GET /api/v1/partners — customers / suppliers (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["partners"])


@router.get("/partners")
def list_partners(
    request: Request,
    _auth: HmacAuth,
    role: str | None = Query(None, description="customer|supplier|both"),
    q: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    store = get_store()
    items = store.partners(role=role, q=q, limit=limit)
    return ok_response(
        request_id=get_request_id(request),
        data={"items": items, "count": len(items), "tenant_id": str(store.tenant_id)},
    )
