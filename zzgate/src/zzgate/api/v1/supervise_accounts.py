"""GET/POST /api/v1/auth/supervise-accounts — 监管账号（HMAC · 包 AC）。

写仅泽众侧元数据；禁止 ERP 录入写路径。
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.supervise_accounts import (
    create_supervise_account,
    list_supervise_accounts,
)

router = APIRouter(prefix="/auth", tags=["auth-supervise"])


class SuperviseAccountBody(BaseModel):
    login: str = Field(..., min_length=2, max_length=64)
    display_name: str = Field(..., min_length=1, max_length=128)
    role: str = Field(default="readonly", description="boss|ops|warehouse|readonly")
    note: str | None = Field(default=None, max_length=500)
    tenant_id: str | None = Field(
        default=None,
        description="默认取鉴权租户；仅泽众侧元数据",
    )


@router.get("/supervise-accounts")
def get_supervise_accounts(
    request: Request,
    auth: HmacAuth,
    role: str | None = Query(default=None),
    active_only: bool = Query(default=False),
    tenant_id: str | None = Query(
        default=None,
        description="可选过滤；默认当前鉴权租户",
    ),
) -> dict:
    tid = tenant_id or str(auth.tenant_id)
    payload = list_supervise_accounts(
        tenant_id=tid,
        role=role,
        active_only=active_only,
    )
    payload["tenant_id"] = tid
    return ok_response(request_id=get_request_id(request), data=payload)


@router.post("/supervise-accounts")
def post_supervise_account(
    body: SuperviseAccountBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """创建监管账号（只写泽众侧元数据；不写原 ERP）。"""
    tid = (body.tenant_id or str(auth.tenant_id)).strip()
    try:
        payload = create_supervise_account(
            tenant_id=tid,
            login=body.login,
            display_name=body.display_name,
            role=body.role,
            note=body.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=payload)
