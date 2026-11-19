"""GET /api/v1/finance — finance snapshot (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.metric_schema import METRIC_SCHEMA_VERSION
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["finance"])


@router.get("/finance")
def get_finance(request: Request, _auth: HmacAuth) -> dict:
    store = get_store()
    data = store.finance()
    data = {
        **data,
        "tenant_id": str(store.tenant_id),
        "metric_schema_version": METRIC_SCHEMA_VERSION,
    }
    return ok_response(request_id=get_request_id(request), data=data)
