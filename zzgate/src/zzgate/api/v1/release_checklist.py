"""发布检查清单 API（必做包 O）。默认跳过完整 pytest（请用 CLI）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.release_checklist import (
    report_to_markdown,
    run_release_checklist,
)

router = APIRouter(prefix="/ops/release-check", tags=["release-check"])


@router.get("", response_model=None)
@router.post("", response_model=None)
def release_check(
    request: Request,
    _auth: HmacAuth,
    fmt: str = Query(default="json", pattern="^(json|markdown)$"),
    run_pytest: bool = Query(default=False),
) -> dict | PlainTextResponse:
    """门禁：迁移链 + OpenAPI 漂移；（可选）pytest。"""
    report = run_release_checklist(run_pytest=run_pytest)
    if fmt == "markdown":
        return PlainTextResponse(
            report_to_markdown(report),
            media_type="text/markdown; charset=utf-8",
            headers={"X-Request-ID": get_request_id(request)},
        )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
