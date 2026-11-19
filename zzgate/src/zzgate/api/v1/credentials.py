"""API 凭证吊销（包 F）+ 密钥轮换双轨（包 K）。"""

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
from zzgate.core.key_rotation import DEFAULT_GRACE_HOURS, get_rotation_store
from zzgate.core.scopes import normalize_scopes
from zzgate.services.audit import get_audit_sink
from zzgate.services.tenant_provision import lookup_provisioned_credential

router = APIRouter(prefix="/ops/credentials", tags=["ops-credentials"])


class RevokeBody(BaseModel):
    api_key: str = Field(..., min_length=1, description="要吊销的 Api-Key（演示占位）")
    reason: str = Field(default="operator_revoke")


class RotateBody(BaseModel):
    api_key: str | None = Field(
        default=None,
        description="要轮换的旧 Api-Key；默认=调用方自身",
    )
    grace_hours: float = Field(
        default=DEFAULT_GRACE_HOURS,
        ge=0.01,
        le=720,
        description="新旧并存窗口（小时）",
    )
    reason: str = Field(default="scheduled_rotation")


class RotateCompleteBody(BaseModel):
    rotation_id: str = Field(..., min_length=1)
    reason: str = Field(default="rotation_complete")


def _resolve_cred(api_key: str):
    return lookup_demo_credential(api_key) or lookup_provisioned_credential(api_key)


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


@router.post("/rotate")
def rotate_credential(body: RotateBody, request: Request, auth: HmacAuth) -> dict:
    """启动双轨轮换：发新 Key，旧 Key 在 grace 窗口内仍可用。"""
    old_key = (body.api_key or auth.api_key).strip()
    cred = _resolve_cred(old_key)
    if cred is None:
        raise HTTPException(status_code=404, detail="unknown Api-Key")
    # 仅允许同租户轮换
    if cred.tenant_id != auth.tenant_id:
        raise HTTPException(status_code=403, detail="cannot rotate another tenant key")

    scopes = normalize_scopes(getattr(cred, "scopes", None) or auth.scopes)
    try:
        window, new_secret = get_rotation_store().start(
            old_api_key=old_key,
            tenant_id=cred.tenant_id,
            tenant_code=cred.tenant_code,
            scopes=scopes,
            grace_hours=body.grace_hours,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    tip = window.tip_payload()
    get_audit_sink().append(
        event_type="secret.rotate",
        tenant_id=str(auth.tenant_id),
        actor=str(auth.tenant_id),
        request_id=get_request_id(request),
        resource=f"api_key:{old_key}",
        detail={
            "action": "rotate_start",
            "rotation_id": window.rotation_id,
            "old_api_key": old_key,
            "new_api_key": window.new_api_key,
            "grace_hours": body.grace_hours,
            "reason": body.reason,
        },
    )
    return ok_response(
        request_id=get_request_id(request),
        data={
            **tip,
            "new_api_secret": new_secret,  # 仅展示一次；占位演示密钥
            "message": "dual-track started; switch clients before grace_until",
            "note": "new_api_secret shown once; placeholders only — not production",
        },
    )


@router.get("/rotations")
def list_rotations(request: Request, _auth: HmacAuth) -> dict:
    items = get_rotation_store().list_windows()
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": items,
            "count": len(items),
            "default_grace_hours": DEFAULT_GRACE_HOURS,
        },
    )


@router.post("/rotate/complete")
def complete_rotation(
    body: RotateCompleteBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """提前结束并存窗口：旧 Key 立即退役。"""
    try:
        done = get_rotation_store().complete(body.rotation_id.strip())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    tip = done.tip_payload()
    get_audit_sink().append(
        event_type="secret.rotate",
        tenant_id=str(auth.tenant_id),
        actor=str(auth.tenant_id),
        request_id=get_request_id(request),
        resource=f"rotation:{body.rotation_id}",
        detail={
            "action": "rotate_complete",
            "rotation_id": done.rotation_id,
            "old_api_key": done.old_api_key,
            "new_api_key": done.new_api_key,
            "reason": body.reason,
        },
    )
    return ok_response(
        request_id=get_request_id(request),
        data={
            **tip,
            "message": "rotation completed; old Api-Key retired",
        },
    )
