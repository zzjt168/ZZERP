"""POST /api/v1/ai/remediation-plan · GET /ai/remediation-guard（HMAC · 包 AG）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store
from zzgate.services.remediation_plan import (
    build_remediation_plan,
    run_remediation_guard,
)

router = APIRouter(prefix="/ai", tags=["ai-kill-issues"])


class RemediationPlanBody(BaseModel):
    issue_id: str | None = Field(
        default=None,
        description="选定问题点 ID；与 choice_id / priority 三选一（可组合）",
        max_length=128,
    )
    choice_id: str | None = Field(
        default=None,
        description="老板 issue-choice 返回的 choice_id",
        max_length=128,
    )
    priority: int | None = Field(
        default=None,
        description="按紧急度排序后的第 n 项（1-based）",
        ge=1,
        le=1000,
    )
    execute: bool = Field(
        default=True,
        description="是否立即落泽众侧任务/通知（仍不写原 ERP）",
    )


@router.post("/remediation-plan")
def ai_remediation_plan(
    body: RemediationPlanBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """泽众侧改造计划生成（消灭问题 #9）；执行只落泽众。"""
    try:
        payload = build_remediation_plan(
            tenant_id=str(auth.tenant_id),
            issue_id=body.issue_id,
            choice_id=body.choice_id,
            priority=body.priority,
            execute=bool(body.execute),
            store=get_store(),
            request_id=get_request_id(request),
            actor=str(auth.tenant_id),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=payload)


@router.get("/remediation-guard")
def ai_remediation_guard(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(None, description="可选；默认鉴权租户"),
) -> dict:
    """改造只写泽众、禁写原 ERP 自检（消灭问题 #10）。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    payload = run_remediation_guard(tenant_id=tid)
    return ok_response(request_id=get_request_id(request), data=payload)
