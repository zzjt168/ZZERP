"""GET /api/v1/finance/payment-reconcile — 收款到账核对摘要（HMAC）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.payment_reconcile import (
    VALID_STATUSES,
    build_payment_reconcile_from_fixture,
)

router = APIRouter(tags=["finance-payment-reconcile"])


@router.get("/finance/payment-reconcile")
def payment_reconcile_summary(
    request: Request,
    _auth: HmacAuth,
    status: str | None = Query(
        None,
        description="核对状态：matched / shortfall / overpay",
    ),
    unmatched_only: bool = Query(False, description="仅返回有差额的往来"),
    partner_code: str | None = Query(None),
    min_gap_abs_fen: int = Query(0, ge=0),
    as_of: date | None = Query(None, description="截止日期 YYYY-MM-DD；默认 fixture as_of"),
    overdue_after_days: int = Query(30, ge=1, le=365),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    if status is not None and status not in VALID_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"invalid status; expected one of {sorted(VALID_STATUSES)}",
        )
    try:
        payload = build_payment_reconcile_from_fixture(
            as_of=as_of,
            overdue_after_days=overdue_after_days,
            status=status,
            partner_code=partner_code,
            unmatched_only=unmatched_only,
            min_gap_abs_fen=min_gap_abs_fen,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
