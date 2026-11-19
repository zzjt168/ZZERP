"""GET /api/v1/purchase/receipt-variance — 到货验收差异只读（HMAC · 包 V）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.receipt_variance import (
    VALID_VARIANCE_STATUSES,
    build_receipt_variance_from_fixture,
)

router = APIRouter(tags=["purchase-receipt-variance"])


@router.get("/purchase/receipt-variance")
def purchase_receipt_variance(
    request: Request,
    _auth: HmacAuth,
    status: str | None = Query(
        None,
        description="差异状态：matched / short / over / accept_reject",
    ),
    include_matched: bool = Query(False, description="是否包含完全匹配行"),
    partner_code: str | None = Query(None),
    po_no: str | None = Query(None),
    sku_code: str | None = Query(None),
    as_of: date | None = Query(None, description="截止日期 YYYY-MM-DD；默认 fixture as_of"),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    if status is not None and status not in VALID_VARIANCE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"invalid status; expected one of {sorted(VALID_VARIANCE_STATUSES)}",
        )
    try:
        payload = build_receipt_variance_from_fixture(
            as_of=as_of,
            partner_code=partner_code,
            po_no=po_no,
            sku_code=sku_code,
            status=status,
            include_matched=include_matched,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
