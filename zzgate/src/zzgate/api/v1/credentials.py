"""API 凭证一键吊销（包 F）。吊销后签名拒绝；SLA ≤60s。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.credential_revoke import (
    REVOCATION_PROPAGATION_SECONDS,
    get_revocation_store,
)
from zzgate.core.demo_credentials import lookup_demo_credential
from zzgate.services.audit import get_audit_sink

router = APIRouter(prefix="/ops/credentials", tags=["ops-credentials"])


class RevokeBody(BaseModel):
    api_key: str = Field(..., min_length=1, description="要吊销的 Api-Key（演示占位）")
    reason: str = Field(default="operator_revoke")


@router.post("/revoke")
def revoke_credential(body: RevokeBody, request: Request, auth: HmacAuth) -> dict:
    """一键吊销。调用方自身密钥若已吊销会在鉴权阶段被拒。"""
    target = body.api_key.strip()
    if lookup_demo_credential(target) is None:
        raise HTTPException(status_code=404, detail="unknown Api-Key")
    if get_revocation_store().is_revoked(auth.api_key):
        # 理论上 require_hmac 已拦；双保险
        raise HTTPException(status_code=401, detail="caller Api-Key revoked")

    record = get_revocation_store().revoke(
        target,
        reason=body.reason,
        actor=str(auth.tenant_id),
    )
    get_audit_sink().append(
        event_type="secret.rotate",
        tenant_id=str(auth.tenant_id),
        actor=str(auth.tenant_id),
        request_id=get_request_id(request),
        resource=f"api_key:{target}",
        detail={
            "action": "revoke",
            "api_key": target,
            "reason": body.reason,
            "propagation_sla_seconds": REVOCATION_PROPAGATION_SECONDS,
        },
    )
    return ok_response(
        request_id=get_request_id(request),
        data={
            **record.as_dict(),
            "message": "revoked; signatures rejected immediately in-process "
            f"(propagation SLA {REVOCATION_PROPAGATION_SECONDS}s)",
        },
    )


@router.get("/revoked")
def list_revoked(request: Request, _auth: HmacAuth) -> dict:
    items = [r.as_dict() for r in get_revocation_store().list_revoked()]
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": items,
            "count": len(items),
            "propagation_sla_seconds": REVOCATION_PROPAGATION_SECONDS,
        },
    )
