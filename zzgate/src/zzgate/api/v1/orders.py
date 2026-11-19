"""GET /api/v1/orders — documents / sale orders (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["orders"])


@router.get("/orders")
def list_orders(
    request: Request,
    _auth: HmacAuth,
    doc_type: str | None = Query(None),
    partner_code: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    store = get_store()
    items = store.orders(doc_type=doc_type, partner_code=partner_code, limit=limit)
    return ok_response(
        request_id=get_request_id(request),
        data={"items": items, "count": len(items), "tenant_id": str(store.tenant_id)},
    )
