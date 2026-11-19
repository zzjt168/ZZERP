"""GET /api/v1/sales/rank — 近 N 日畅销/滞销榜（HMAC · 包 S）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store
from zzgate.services.sales_rank import build_sales_rank

router = APIRouter(tags=["sales-rank"])


@router.get("/sales/rank")
def sales_rank(
    request: Request,
    _auth: HmacAuth,
    window_days: int = Query(30, ge=1, le=365, description="统计窗口天数"),
    as_of: date | None = Query(
        None,
        description="窗口截止日 YYYY-MM-DD；默认取 fixture finance.as_of_date",
    ),
    limit: int = Query(10, ge=1, le=100, description="畅销/滞销各取前 N"),
    sku_code: str | None = Query(None),
    warehouse_code: list[str] | None = Query(
        None,
        description="可重复；限定库存快照仓库（影响滞销压货排序）",
    ),
) -> dict:
    """近 N 日畅销（hot）与滞销（slow）榜。"""
    store = get_store()
    effective_as_of = as_of
    if effective_as_of is None:
        raw = (store.finance() or {}).get("as_of_date")
        if raw:
            effective_as_of = date.fromisoformat(str(raw)[:10])
    try:
        payload = build_sales_rank(
            orders=store.orders(limit=500),
            stock_rows=store.stock(),
            products=store.products(limit=500),
            as_of=effective_as_of,
            window_days=window_days,
            limit=limit,
            sku_code=sku_code,
            warehouse_codes=warehouse_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)
