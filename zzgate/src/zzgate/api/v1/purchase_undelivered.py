"""GET /api/v1/purchase/undelivered — 采购未到货清单（HMAC · 包 V）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.purchase_undelivered import build_purchase_undelivered_from_fixture

router = APIRouter(tags=["purchase-undelivered"])


@router.get("/purchase/undelivered")
def purchase_undelivered_list(
    request: Request,
    _auth: HmacAuth,
    partner_code: str | None = Query(None),
    po_no: str | None = Query(None, description="采购订单号"),
    sku_code: str | None = Query(None),
    min_open_qty: float = Query(0.0, ge=0, description="最小未到货数量阈值"),
    as_of: date | None = Query(None, description="截止日期 YYYY-MM-DD；默认 fixture as_of"),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    try:
        payload = build_purchase_undelivered_from_fixture(
            as_of=as_of,
            partner_code=partner_code,
            po_no=po_no,
            sku_code=sku_code,
            min_open_qty=min_open_qty,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
