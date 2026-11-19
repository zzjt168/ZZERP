"""GET /api/v1/sales/returns — 销售退货列表与金额汇总（HMAC · 包 W）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store
from zzgate.services.sales_returns import build_sales_returns

router = APIRouter(tags=["sales-returns"])


@router.get("/sales/returns")
def list_sales_returns(
    request: Request,
    _auth: HmacAuth,
    partner_code: str | None = Query(None),
    status: str | None = Query(None, description="如 posted"),
    date_from: date | None = Query(None, description="业务日起 YYYY-MM-DD"),
    date_to: date | None = Query(None, description="业务日止 YYYY-MM-DD"),
    limit: int = Query(100, ge=1, le=500),
    include_deleted: bool = Query(False),
) -> dict:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=400, detail="date_from must be <= date_to")
    store = get_store()
    payload = build_sales_returns(
        store.orders(limit=500, include_deleted=include_deleted),
        partner_code=partner_code,
        status=status,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
    payload["tenant_id"] = str(store.tenant_id)
    payload["include_deleted"] = include_deleted
    return ok_response(request_id=get_request_id(request), data=payload)
