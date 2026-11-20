"""GET /api/v1/ai/auto-gate — 自动处理人审闸门（HMAC · 包 AI · #12）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.auto_gate import get_auto_gate_report
from zzgate.services.readonly_data import get_store

router = APIRouter(prefix="/ai", tags=["ai-close-gate"])


@router.get("/auto-gate")
def ai_auto_gate(
    request: Request,
    auth: HmacAuth,
    issue_id: str | None = Query(None, description="问题点 ID"),
    choice_id: str | None = Query(None, description="issue-choice 的 choice_id"),
    priority: int | None = Query(None, ge=1, le=1000, description="紧急度第 n 项"),
    urgency: float | None = Query(None, ge=0, le=100, description="显式紧急度覆盖"),
    category: str | None = Query(None, max_length=64, description="显式类别覆盖"),
    mode: str = Query("auto", description="auto | priority_n | manual"),
) -> dict:
    """自动处理人审闸门：规则表 + 对当前问题点的判定。"""
    try:
        payload = get_auto_gate_report(
            tenant_id=str(auth.tenant_id),
            issue_id=issue_id,
            choice_id=choice_id,
            priority=priority,
            urgency=urgency,
            category=category,
            mode=mode,
            store=get_store(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=payload)
