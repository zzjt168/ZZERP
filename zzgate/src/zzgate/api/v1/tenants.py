"""租户一键开通 API（包 G）。"""

from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.crypto import MasterKeyError
from zzgate.services.audit import get_audit_sink
from zzgate.services.tenant_provision import (
    get_provision_store,
    provision_tenant,
)

router = APIRouter(prefix="/ops/tenants", tags=["ops-tenants"])


class ProvisionBody(BaseModel):
    tenant_code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(default="", max_length=128)
    adapter_type: str = Field(default="gjp", pattern="^(gjp|zz_native|csv)$")
    timezone: str = Field(default="Asia/Shanghai")
    create_db_dsn_slot: bool = Field(
        default=True,
        description="创建 encrypted db_dsn slot (empty placeholder; no real DSN)",
    )
    m0_checked_ids: list[str] = Field(default_factory=list)


@router.post("/provision")
def provision(body: ProvisionBody, request: Request, auth: HmacAuth) -> dict:
    """建租户 + 加密凭证槽 + 发 API Key + 挂 M0 自检。需现有 HMAC（演示钥）调用。"""
    master = os.environ.get("ZZ_MASTER_KEY", "").strip()
    if not master:
        # 本机/CI 演示占位；禁止当生产密钥
        master = "zzgate-dev-master-key-not-real"
    try:
        result = provision_tenant(
            tenant_code=body.tenant_code,
            name=body.name or body.tenant_code,
            adapter_type=body.adapter_type,
            tz_name=body.timezone,
            master_key=master,
            db_dsn_placeholder="" if body.create_db_dsn_slot else None,
            m0_checked_ids=body.m0_checked_ids,
        )
    except MasterKeyError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    get_audit_sink().append(
        event_type="secret.rotate",
        tenant_id=str(auth.tenant_id),
        actor=str(auth.tenant_id),
        request_id=get_request_id(request),
        resource=f"tenant:{result.tenant.tenant_code}",
        detail={
            "action": "provision",
            "new_tenant_id": result.tenant.tenant_id,
            "adapter_type": result.tenant.adapter_type,
        },
    )
    return ok_response(request_id=get_request_id(request), data=result.as_dict())


@router.get("")
def list_provisioned(request: Request, _auth: HmacAuth) -> dict:
    items = [t.as_public_dict() for t in get_provision_store().list_tenants()]
    return ok_response(
        request_id=get_request_id(request),
        data={"items": items, "count": len(items)},
    )
