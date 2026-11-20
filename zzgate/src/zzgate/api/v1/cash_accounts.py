"""GET /api/v1/finance/accounts — 资金账户余额只读（HMAC · 包 Y）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.cash_accounts import (
    VALID_ACCOUNT_TYPES,
    build_cash_accounts_from_fixture,
)

router = APIRouter(tags=["finance-accounts"])


@router.get("/finance/accounts")
def finance_accounts_list(
    request: Request,
    _auth: HmacAuth,
    account_type: str | None = Query(
        None,
        description="账户类型：cash / bank",
    ),
    account_code: str | None = Query(None, description="账户编码精确过滤"),
    active_only: bool = Query(True, description="默认仅返回启用账户"),
    as_of: date | None = Query(None, description="截止日期 YYYY-MM-DD；默认 fixture as_of"),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    if account_type is not None and account_type not in VALID_ACCOUNT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"invalid account_type; expected one of {sorted(VALID_ACCOUNT_TYPES)}",
        )
    try:
        payload = build_cash_accounts_from_fixture(
            as_of=as_of,
            account_type=account_type,
            account_code=account_code,
            active_only=active_only,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
