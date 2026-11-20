"""GET/PATCH /api/v1/ai/remediation/{id} — 执行进度与闭环回写（HMAC · 包 AI · #11）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.remediation_plan import (
    get_remediation_progress,
    patch_remediation_status,
    update_remediation_task_status,
)

router = APIRouter(prefix="/ai", tags=["ai-close-gate"])


class RemediationStatusBody(BaseModel):
    status: str = Field(
        ...,
        description=(
            "目标状态：in_progress | pending_confirm | resolved | cancelled "
            "（及 AG 兼容 landed/draft 合法迁移）"
        ),
        min_length=1,
        max_length=64,
    )
    note: str | None = Field(
        default=None,
        description="状态变更备注（白话）",
        max_length=240,
    )


class RemediationTaskStatusBody(BaseModel):
    status: str = Field(
        ...,
        description="任务状态：open | done",
        min_length=1,
        max_length=32,
    )


@router.get("/remediation/{plan_id}")
def ai_remediation_get(
    plan_id: str,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """执行进度与闭环视图（消灭问题 #11）。"""
    try:
        payload = get_remediation_progress(
            plan_id=plan_id,
            tenant_id=str(auth.tenant_id),
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg else 400
        raise HTTPException(status_code=code, detail=msg) from exc
    return ok_response(request_id=get_request_id(request), data=payload)


@router.patch("/remediation/{plan_id}")
def ai_remediation_patch(
    plan_id: str,
    body: RemediationStatusBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """闭环状态机回写：进行中 → 待人确认 / 已消灭（只写泽众）。"""
    try:
        payload = patch_remediation_status(
            plan_id=plan_id,
            tenant_id=str(auth.tenant_id),
            status=body.status,
            note=body.note,
            request_id=get_request_id(request),
            actor=str(auth.tenant_id),
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg else 400
        raise HTTPException(status_code=code, detail=msg) from exc
    return ok_response(request_id=get_request_id(request), data=payload)


@router.patch("/remediation/{plan_id}/tasks/{task_id}")
def ai_remediation_task_patch(
    plan_id: str,
    task_id: str,
    body: RemediationTaskStatusBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """泽众侧任务完成回写；可自动推进计划状态。"""
    try:
        # 校验任务归属 plan
        from zzgate.services.remediation_plan import get_remediation_store

        task = get_remediation_store().get_task(task_id)
        if task is None:
            raise ValueError(f"task_id not found: {task_id!r}")
        if task.plan_id != str(plan_id):
            raise ValueError("task does not belong to plan")
        payload = update_remediation_task_status(
            task_id=task_id,
            tenant_id=str(auth.tenant_id),
            status=body.status,
            request_id=get_request_id(request),
            actor=str(auth.tenant_id),
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg else 400
        raise HTTPException(status_code=code, detail=msg) from exc
    return ok_response(request_id=get_request_id(request), data=payload)
