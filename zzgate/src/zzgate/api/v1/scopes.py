"""API 作用域目录与当前密钥 scopes（必做包 K）。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.scopes import expand_scopes, scopes_catalog

router = APIRouter(prefix="/ops", tags=["ops-scopes"])


@router.get("/scopes")
def list_scopes(request: Request, auth: HmacAuth) -> dict:
    """返回作用域目录 + 当前密钥已授予的 scopes。"""
    catalog = scopes_catalog()
    granted = sorted(expand_scopes(auth.scopes))
    return ok_response(
        request_id=get_request_id(request),
        data={
            **catalog,
            "principal": {
                "api_key": auth.api_key,
                "tenant_id": str(auth.tenant_id),
                "tenant_code": auth.tenant_code,
                "role": auth.role,
                "scopes": sorted(auth.scopes),
                "scopes_expanded": granted,
            },
        },
    )
