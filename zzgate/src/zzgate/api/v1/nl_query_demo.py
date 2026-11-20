"""POST /api/v1/ai/nl-query-demo — 自然语言查数 Demo（HMAC · 包 AC · Stage-1）。"""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.nl_query_demo import run_nl_query_demo
from zzgate.services.readonly_data import get_store

router = APIRouter(prefix="/ai", tags=["ai-nl-query"])


class NlQueryBody(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000, description="自然语言问题")


@router.post("/nl-query-demo")
def nl_query_demo(
    body: NlQueryBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """Stage-1：mock 解析 → 白名单只读 API（复制库）；禁止 SQL / 写原库。"""
    store = get_store()
    payload = run_nl_query_demo(
        body.question,
        tenant_id=str(auth.tenant_id),
        store=store,
        request_id=get_request_id(request),
        actor=str(auth.tenant_id),
    )
    return ok_response(request_id=get_request_id(request), data=payload)
