"""GET /api/v1/sales/staff-rank — 业务员销售排行（HMAC · 包 AA）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store
from zzgate.services.staff_sales_rank import build_staff_sales_rank

router = APIRouter(tags=["staff-sales-rank"])


@router.get("/sales/staff-rank")
def staff_sales_rank(
    request: Request,
    _auth: HmacAuth,
    period: str = Query("day", description="day|month"),
    as_of: date | None = Query(
        None,
        description="截止日 YYYY-MM-DD；默认取 fixture finance.as_of_date",
    ),
    limit: int = Query(50, ge=1, le=200),
    staff_code: str | None = Query(None),
) -> dict:
    """业务员销售排行：日/月 · 金额与单量。"""
    store = get_store()
    effective = as_of
    if effective is None:
        raw = (store.finance() or {}).get("as_of_date")
        if raw:
            effective = date.fromisoformat(str(raw)[:10])
    try:
        payload = build_staff_sales_rank(
            orders=store.orders(limit=500),
            period=period,
            as_of=effective,
            limit=limit,
            staff_code=staff_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)
