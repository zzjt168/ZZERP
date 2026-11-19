"""GET /api/v1/ar/collection — 应收催收清单（逾期 / 账龄筛选，HMAC）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.ar_collection import VALID_BUCKETS, build_collection_from_ar_fixture

router = APIRouter(tags=["ar-collection"])


@router.get("/ar/collection")
def ar_collection_list(
    request: Request,
    _auth: HmacAuth,
    overdue_only: bool = Query(False, description="仅返回逾期金额>0"),
    aging_bucket: str | None = Query(
        None,
        description="账龄桶：b0_30 / b31_60 / b61_90 / b90_plus（该桶金额>0）",
    ),
    min_overdue_fen: int = Query(0, ge=0),
    min_closing_fen: int = Query(0, ge=0),
    partner_code: str | None = Query(None),
    as_of: date | None = Query(None, description="截止日期 YYYY-MM-DD；默认 fixture as_of"),
    overdue_after_days: int = Query(30, ge=1, le=365),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    if aging_bucket is not None and aging_bucket not in VALID_BUCKETS:
        raise HTTPException(
            status_code=400,
            detail=f"invalid aging_bucket; expected one of {sorted(VALID_BUCKETS)}",
        )
    try:
        payload = build_collection_from_ar_fixture(
            as_of=as_of,
            overdue_after_days=overdue_after_days,
            overdue_only=overdue_only,
            aging_bucket=aging_bucket,
            min_overdue_fen=min_overdue_fen,
            min_closing_fen=min_closing_fen,
            partner_code=partner_code,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
