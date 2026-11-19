"""GET /api/v1/ap/balance-summary — 供应商应付余额摘要（HMAC · 包 V）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.ap_balance_summary import (
    VALID_AP_STATUSES,
    build_ap_balance_summary_from_fixture,
)
from zzgate.services.ar_aging import AGING_BUCKETS

router = APIRouter(tags=["ap-balance-summary"])

_BUCKET_NAMES = frozenset(name for name, _, _ in AGING_BUCKETS)


@router.get("/ap/balance-summary")
def ap_balance_summary(
    request: Request,
    _auth: HmacAuth,
    status: str | None = Query(
        None,
        description="应付状态：ok / overdue / zero",
    ),
    overdue_only: bool = Query(False, description="仅逾期应付"),
    partner_code: str | None = Query(None),
    min_closing_fen: int = Query(0, ge=0),
    aging_bucket: str | None = Query(
        None,
        description="账龄桶：b0_30 / b31_60 / b61_90 / b90_plus",
    ),
    as_of: date | None = Query(None, description="截止日期 YYYY-MM-DD；默认 fixture as_of"),
    overdue_after_days: int = Query(30, ge=1, le=365),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    if status is not None and status not in VALID_AP_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"invalid status; expected one of {sorted(VALID_AP_STATUSES)}",
        )
    if aging_bucket is not None and aging_bucket not in _BUCKET_NAMES:
        raise HTTPException(
            status_code=400,
            detail=f"invalid aging_bucket; expected one of {sorted(_BUCKET_NAMES)}",
        )
    try:
        payload = build_ap_balance_summary_from_fixture(
            as_of=as_of,
            overdue_after_days=overdue_after_days,
            status=status,
            partner_code=partner_code,
            overdue_only=overdue_only,
            min_closing_fen=min_closing_fen,
            aging_bucket=aging_bucket,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
