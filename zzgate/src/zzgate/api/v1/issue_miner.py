"""GET /api/v1/ai/issues · /ai/top-issue · POST /ai/issue-choice（HMAC · 包 AF）
+ GET /ai/issues/{id}/evidence（包 AH · 精髓 #8）。
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.issue_miner import (
    build_issue_evidence,
    get_top_issue,
    list_issues_with_disposition,
    record_issue_choice,
    record_issue_disposition,
)
from zzgate.services.readonly_data import get_store

router = APIRouter(prefix="/ai", tags=["ai-find-direction"])


class IssueChoiceBody(BaseModel):
    mode: str = Field(
        ...,
        description="auto | priority_n",
        min_length=1,
        max_length=32,
    )
    priority: int | None = Field(
        default=None,
        description="priority_n 时必填：优先第几项（1-based）",
        ge=1,
        le=1000,
    )
    n: int | None = Field(
        default=None,
        description="priority 的别名（兼容）",
        ge=1,
        le=1000,
    )


class IssueDispositionBody(BaseModel):
    issue_id: str = Field(..., min_length=1, max_length=128)
    action: str = Field(
        ...,
        description="adopt | ignore",
        min_length=1,
        max_length=16,
    )


@router.get("/issues")
def ai_issues(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(None, description="可选；默认鉴权租户"),
    limit: int = Query(50, ge=1, le=200),
) -> dict:
    """问题点挖掘清单（紧急度降序 · 找方向 #5；含采纳/忽略状态）。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    payload = list_issues_with_disposition(
        get_store(),
        tenant_id=tid,
        limit=limit,
    )
    return ok_response(request_id=get_request_id(request), data=payload)


@router.get("/issues/{issue_id}/evidence")
def ai_issue_evidence(
    issue_id: str,
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(None, description="可选；默认鉴权租户"),
) -> dict:
    """问题证据链可对拍（找方向 #8）：点开核对单据/指标。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    try:
        payload = build_issue_evidence(
            tenant_id=tid,
            issue_id=issue_id,
            store=get_store(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=payload)


@router.get("/top-issue")
def ai_top_issue(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(None, description="可选；默认鉴权租户"),
) -> dict:
    """最严重项老板提醒（找方向 #6）。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    payload = get_top_issue(get_store(), tenant_id=tid)
    return ok_response(request_id=get_request_id(request), data=payload)


@router.post("/issue-choice")
def ai_issue_choice(
    body: IssueChoiceBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """老板选择：自动处理 / 优先第几项（找方向 #7 · 兼容旧路径）。只记泽众侧。"""
    n = body.priority if body.priority is not None else body.n
    try:
        payload = record_issue_choice(
            tenant_id=str(auth.tenant_id),
            mode=body.mode,
            priority=n,
            store=get_store(),
            request_id=get_request_id(request),
            actor=str(auth.tenant_id),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=payload)


@router.post("/issue-disposition")
def ai_issue_disposition(
    body: IssueDispositionBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """找方向主路径：每条问题采纳 / 忽略；未采纳则第 3 步锁定。"""
    try:
        payload = record_issue_disposition(
            tenant_id=str(auth.tenant_id),
            issue_id=body.issue_id,
            action=body.action,
            store=get_store(),
            request_id=get_request_id(request),
            actor=str(auth.tenant_id),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=payload)
