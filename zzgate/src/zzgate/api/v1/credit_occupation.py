"""GET /api/v1/finance/credit-occupation — 客户信用占用视图（HMAC）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.credit_occupation import (
    DEFAULT_NEAR_LIMIT_BPS,
    VALID_CREDIT_STATUSES,
    build_credit_occupation_from_fixture,
)

router = APIRouter(tags=["finance-credit-occupation"])


@router.get("/finance/credit-occupation")
def credit_occupation_view(
    request: Request,
    _auth: HmacAuth,
    status: str | None = Query(
        None,
        description="占用状态：ok / near_limit / over_limit / unlimited",
    ),
    over_limit_only: bool = Query(False, description="仅超额客户"),
    partner_code: str | None = Query(None),
    min_occupation_fen: int = Query(0, ge=0),
    near_limit_bps: int = Query(
        DEFAULT_NEAR_LIMIT_BPS,
        ge=1,
        le=10000,
        description="接近额度告警阈值（万分比，默认 8000=80%）",
    ),
    as_of: date | None = Query(None, description="截止日期 YYYY-MM-DD；默认 fixture as_of"),
    overdue_after_days: int = Query(30, ge=1, le=365),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    if status is not None and status not in VALID_CREDIT_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"invalid status; expected one of {sorted(VALID_CREDIT_STATUSES)}",
        )
    try:
        payload = build_credit_occupation_from_fixture(
            as_of=as_of,
            overdue_after_days=overdue_after_days,
            near_limit_bps=near_limit_bps,
            status=status,
            partner_code=partner_code,
            over_limit_only=over_limit_only,
            min_occupation_fen=min_occupation_fen,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
