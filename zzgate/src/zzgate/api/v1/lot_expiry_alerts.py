"""GET /api/v1/stock/lot-expiry-alerts — 批次/效期临期预警（HMAC · 包 Z）。

无批次数据时返回空列表，不报错。
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.lot_expiry_alerts import (
    DEFAULT_CRITICAL_DAYS,
    DEFAULT_WITHIN_DAYS,
    VALID_LOT_STATUSES,
    build_lot_expiry_alerts,
    build_lot_expiry_alerts_from_fixture,
)
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["lot-expiry-alerts"])


@router.get("/stock/lot-expiry-alerts")
def stock_lot_expiry_alerts(
    request: Request,
    _auth: HmacAuth,
    as_of: date | None = Query(
        None,
        description="基准日 YYYY-MM-DD；默认 fixture finance.as_of_date 或今天",
    ),
    within_days: int = Query(
        DEFAULT_WITHIN_DAYS,
        ge=0,
        le=365,
        description="临期窗口天数",
    ),
    critical_days: int = Query(
        DEFAULT_CRITICAL_DAYS,
        ge=0,
        le=365,
        description="危急窗口天数（须 ≤ within_days）",
    ),
    sku_code: str | None = Query(None),
    warehouse_code: str | None = Query(None),
    status: str | None = Query(
        None,
        description="expired / critical / warning / ok",
    ),
    include_ok: bool = Query(False, description="是否包含未临期批次"),
    use_demo_lots: bool = Query(
        False,
        description="true 时加载 lot_expiry_fixture；默认读 store.lots（无则空列表）",
    ),
    limit: int = Query(200, ge=1, le=500),
) -> dict:
    if status is not None and status not in VALID_LOT_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"invalid status; expected one of {sorted(VALID_LOT_STATUSES)}",
        )
    store = get_store()
    effective = as_of
    if effective is None:
        raw = (store.finance() or {}).get("as_of_date")
        if raw:
            effective = date.fromisoformat(str(raw)[:10])
    try:
        if use_demo_lots:
            payload = build_lot_expiry_alerts_from_fixture(
                as_of=effective,
                within_days=within_days,
                critical_days=critical_days,
                sku_code=sku_code,
                warehouse_code=warehouse_code,
                include_ok=include_ok,
                status=status,
                limit=limit,
            )
        else:
            payload = build_lot_expiry_alerts(
                store.lots(),
                as_of=effective,
                within_days=within_days,
                critical_days=critical_days,
                sku_code=sku_code,
                warehouse_code=warehouse_code,
                include_ok=include_ok,
                status=status,
                limit=limit,
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)
