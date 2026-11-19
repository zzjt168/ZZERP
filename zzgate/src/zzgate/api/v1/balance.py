"""GET /api/v1/balance — AR/AP balances (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["balance"])


@router.get("/balance")
def list_balance(
    request: Request,
    _auth: HmacAuth,
    balance_side: str | None = Query("AR"),
    partner_code: str | None = Query(None),
) -> dict:
    store = get_store()
    items = store.balances(balance_side=balance_side, partner_code=partner_code)
    return ok_response(
        request_id=get_request_id(request),
        data={"items": items, "count": len(items), "tenant_id": str(store.tenant_id)},
    )
