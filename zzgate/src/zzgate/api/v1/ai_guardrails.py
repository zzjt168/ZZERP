"""GET /api/v1/ai/guardrail-check · /ai/audit — AI 护栏自检与调用审计（HMAC · 包 AC）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.ai_guardrails import list_ai_audit, run_guardrail_self_check

router = APIRouter(prefix="/ai", tags=["ai-guardrails"])


@router.get("/guardrail-check")
def ai_guardrail_check(
    request: Request,
    auth: HmacAuth,
) -> dict:
    """「禁止写原库」护栏自检。"""
    payload = run_guardrail_self_check(tenant_id=str(auth.tenant_id))
    return ok_response(request_id=get_request_id(request), data=payload)


@router.get("/audit")
def ai_audit_list(
    request: Request,
    auth: HmacAuth,
    status: str | None = Query(default=None),
    intent: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    tenant_id: str | None = Query(default=None),
) -> dict:
    """AI 调用审计列表（无 SQL 文本；未写原 ERP）。"""
    tid = tenant_id or str(auth.tenant_id)
    payload = list_ai_audit(
        tenant_id=tid,
        status=status,
        intent=intent,
        limit=limit,
    )
    return ok_response(request_id=get_request_id(request), data=payload)
