"""GET /api/v1/sale-preview — dry-run stock / margin check (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.metric_schema import METRIC_SCHEMA_VERSION
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["sale-preview"])


@router.get("/sale-preview")
def sale_preview(
    request: Request,
    _auth: HmacAuth,
    sku_code: str = Query(..., min_length=1),
    qty: float = Query(..., gt=0),
    warehouse_code: str | None = Query(None),
) -> dict:
    store = get_store()
    preview = store.sale_preview(
        sku_code=sku_code,
        qty=qty,
        warehouse_code=warehouse_code,
    )
    preview["tenant_id"] = str(store.tenant_id)
    preview["metric_schema_version"] = METRIC_SCHEMA_VERSION
    return ok_response(request_id=get_request_id(request), data=preview)
