"""meta/schema 口径版本对比 API（包 L）。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.metric_schema import build_metric_schema
from zzgate.services.schema_diff import (
    diff_against_current,
    diff_metric_schemas,
    report_to_markdown,
)

router = APIRouter(prefix="/meta/schema", tags=["meta-schema-diff"])


@router.get("/diff", response_model=None)
def get_schema_diff(
    request: Request,
    _auth: HmacAuth,
    left_path: str | None = Query(
        default=None,
        description="左侧（旧版）schema JSON 路径；相对进程 CWD",
    ),
    fmt: str = Query(default="json"),
) -> dict | PlainTextResponse:
    """对比磁盘快照 vs 当前口径；未传 left_path 时返回与自身对比（identical）。"""
    rid = get_request_id(request)
    try:
        if left_path:
            report = diff_against_current(left_path=left_path)
        else:
            current = build_metric_schema()
            report = diff_metric_schemas(current, current)
    except (OSError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    if (fmt or "json").lower() == "markdown":
        return PlainTextResponse(
            content=report_to_markdown(report),
            media_type="text/markdown; charset=utf-8",
            headers={"X-Request-ID": rid},
        )
    return ok_response(request_id=rid, data=report.as_dict())


@router.post("/diff", response_model=None)
async def post_schema_diff(
    request: Request,
    _auth: HmacAuth,
    fmt: str = Query(default="json"),
) -> dict | PlainTextResponse:
    """Body 为旧版 schema JSON；与当前 ``build_metric_schema()`` 对比。"""
    rid = get_request_id(request)
    try:
        payload: Any = await request.json()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"invalid json body: {exc}") from None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="body must be a schema object")
    report = diff_metric_schemas(payload, build_metric_schema())
    if (fmt or "json").lower() == "markdown":
        return PlainTextResponse(
            content=report_to_markdown(report),
            media_type="text/markdown; charset=utf-8",
            headers={"X-Request-ID": rid},
        )
    return ok_response(request_id=rid, data=report.as_dict())
