"""GET /api/v1/stock — on-hand / available；``/summary`` 多仓；``/turnover`` 周转（HMAC）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store
from zzgate.services.stock_turnover import build_stock_turnover

router = APIRouter(tags=["stock"])


@router.get("/stock/summary")
def stock_summary(
    request: Request,
    _auth: HmacAuth,
    sku_code: str | None = Query(None),
    warehouse_code: list[str] | None = Query(
        None,
        description="可重复；限定参与汇总的仓库编码",
    ),
) -> dict:
    """多仓库存汇总：按 SKU 合计各仓 on-hand / available / reserved。"""
    store = get_store()
    items = store.stock_summary(sku_code=sku_code, warehouse_codes=warehouse_code)
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": items,
            "count": len(items),
            "tenant_id": str(store.tenant_id),
            "sku_filter": sku_code,
            "warehouse_filter": list(warehouse_code) if warehouse_code else None,
        },
    )


@router.get("/stock/turnover")
def stock_turnover(
    request: Request,
    _auth: HmacAuth,
    window_days: int = Query(30, ge=1, le=365, description="销量统计窗口天数"),
    as_of: date | None = Query(
        None,
        description="窗口截止日 YYYY-MM-DD；默认取 fixture finance.as_of_date",
    ),
    sku_code: str | None = Query(None),
    warehouse_code: list[str] | None = Query(
        None,
        description="可重复；限定库存快照仓库",
    ),
) -> dict:
    """库存周转简易指标：sold_qty / days_of_inventory / turnover_rate。"""
    store = get_store()
    effective_as_of = as_of
    if effective_as_of is None:
        raw = (store.finance() or {}).get("as_of_date")
        if raw:
            effective_as_of = date.fromisoformat(str(raw)[:10])
    try:
        payload = build_stock_turnover(
            orders=store.orders(limit=500),
            stock_rows=store.stock(),
            products=store.products(limit=500),
            as_of=effective_as_of,
            window_days=window_days,
            sku_code=sku_code,
            warehouse_codes=warehouse_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)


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
