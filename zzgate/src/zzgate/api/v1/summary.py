"""GET /api/v1/summary — KPI summary (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.metric_schema import METRIC_SCHEMA_VERSION
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["summary"])


@router.get("/summary")
def get_summary(request: Request, _auth: HmacAuth) -> dict:
    store = get_store()
    data = store.summary()
    data["metric_schema_version"] = METRIC_SCHEMA_VERSION
    data["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=data)
