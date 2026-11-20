"""GET /api/v1/stock/transfers/in-transit — 调拨在途清单（HMAC · 包 Y）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.transfer_in_transit import build_transfer_in_transit_from_fixture

router = APIRouter(tags=["stock-transfers"])


@router.get("/stock/transfers/in-transit")
def stock_transfers_in_transit(
    request: Request,
    _auth: HmacAuth,
    sku_code: str | None = Query(None),
    warehouse_from: str | None = Query(None, description="发出仓"),
    warehouse_to: str | None = Query(None, description="目标仓"),
    doc_no: str | None = Query(None, description="调拨单号"),
    min_open_qty: float = Query(0.0, ge=0, description="最小在途数量阈值"),
    as_of: date | None = Query(None, description="截止日期 YYYY-MM-DD；默认 fixture as_of"),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    try:
        payload = build_transfer_in_transit_from_fixture(
            as_of=as_of,
            sku_code=sku_code,
            warehouse_from=warehouse_from,
            warehouse_to=warehouse_to,
            doc_no=doc_no,
            min_open_qty=min_open_qty,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
