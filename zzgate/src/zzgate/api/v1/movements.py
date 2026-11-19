"""GET /api/v1/movements — stock movements (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["movements"])


@router.get("/movements")
def list_movements(
    request: Request,
    _auth: HmacAuth,
    sku_code: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    store = get_store()
    items = store.movements(sku_code=sku_code, limit=limit)
    return ok_response(
        request_id=get_request_id(request),
        data={"items": items, "count": len(items), "tenant_id": str(store.tenant_id)},
    )
