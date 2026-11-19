"""GET /api/v1/stock — on-hand / available qty (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["stock"])


@router.get("/stock")
def list_stock(
    request: Request,
    _auth: HmacAuth,
    sku_code: str | None = Query(None),
    warehouse_code: str | None = Query(None),
) -> dict:
    store = get_store()
    items = store.stock(sku_code=sku_code, warehouse_code=warehouse_code)
    return ok_response(
        request_id=get_request_id(request),
        data={"items": items, "count": len(items), "tenant_id": str(store.tenant_id)},
    )
