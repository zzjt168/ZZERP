"""GET /api/v1/products — product master (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["products"])


@router.get("/products")
def list_products(
    request: Request,
    _auth: HmacAuth,
    q: str | None = Query(None, description="sku/name keyword"),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    store = get_store()
    items = store.products(q=q, limit=limit)
    return ok_response(
        request_id=get_request_id(request),
        data={"items": items, "count": len(items), "tenant_id": str(store.tenant_id)},
    )
