"""GET /api/v1/top-selling — top SKUs by sales (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.metric_schema import METRIC_SCHEMA_VERSION
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["top-selling"])


@router.get("/top-selling")
def top_selling(
    request: Request,
    _auth: HmacAuth,
    limit: int = Query(10, ge=1, le=100),
) -> dict:
    store = get_store()
    items = store.top_selling(limit=limit)
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": items,
            "count": len(items),
            "tenant_id": str(store.tenant_id),
            "metric_schema_version": METRIC_SCHEMA_VERSION,
        },
    )
