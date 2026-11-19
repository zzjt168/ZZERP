"""GET /api/v1/ar/overdue-grades — 应收逾期分级列表（即将到期/已逾期，HMAC）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.ar_overdue_grades import (
    VALID_GRADES,
    build_overdue_grades_from_fixture,
)

router = APIRouter(tags=["ar-overdue-grades"])


@router.get("/ar/overdue-grades")
def ar_overdue_grades_list(
    request: Request,
    _auth: HmacAuth,
    grade: str | None = Query(
        None,
        description="分级过滤：due_soon（即将到期）/ overdue（已逾期）/ current",
    ),
    due_soon_days: int = Query(
        7,
        ge=0,
        le=365,
        description="到期前多少天算「即将到期」窗口",
    ),
    overdue_after_days: int = Query(30, ge=1, le=365),
    partner_code: str | None = Query(None),
    as_of: date | None = Query(None, description="截止日期 YYYY-MM-DD；默认 fixture as_of"),
    include_current: bool = Query(False, description="是否包含未临期的 current 桶"),
    min_remain_fen: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    if grade is not None and grade not in VALID_GRADES:
        raise HTTPException(
            status_code=400,
            detail=f"invalid grade; expected one of {sorted(VALID_GRADES)}",
        )
    if due_soon_days > overdue_after_days:
        raise HTTPException(
            status_code=400,
            detail="due_soon_days cannot exceed overdue_after_days",
        )
    try:
        payload = build_overdue_grades_from_fixture(
            as_of=as_of,
            overdue_after_days=overdue_after_days,
            due_soon_days=due_soon_days,
            grade=grade,
            partner_code=partner_code,
            include_current=include_current,
            min_remain_fen=min_remain_fen,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
