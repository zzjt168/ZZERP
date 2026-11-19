"""弃用别名路由（必做包 O）：兼容窗口内仍可用，响应带 Deprecation/Sunset。

旁路只读；免鉴权与正式 /health、/data-health 对齐。
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request, Response

from zzgate.api.deprecation import deprecation_headers, find_deprecation
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.data_health import build_data_health_report, report_to_markdown
from zzgate.services.demo_tenant import build_demo_pack
from zzgate.services.health import build_health

router = APIRouter(prefix="/legacy", tags=["legacy-deprecated"])


def _apply_deprecation(response: Response, path: str) -> None:
    entry = find_deprecation(path)
    if entry is None:
        return
    for k, v in deprecation_headers(entry).items():
        response.headers[k] = v


@router.get("/health")
def legacy_health(request: Request, response: Response) -> dict:
    """【已弃用】请改用 GET /api/v1/health。"""
    _apply_deprecation(response, "/api/v1/legacy/health")
    payload = build_health()
    return ok_response(
        request_id=get_request_id(request),
        data=payload.model_dump(),
    )


@router.get("/data-health")
def legacy_data_health(
    request: Request,
    response: Response,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict:
    """【已弃用】请改用 GET /api/v1/data-health。"""
    _apply_deprecation(response, "/api/v1/legacy/data-health")
    snapshot = build_demo_pack(include_quality_issues=True)
    report = build_data_health_report(
        tenant_code=snapshot.tenant_code,
        products=snapshot.products,
        partners=snapshot.partners,
        docs=snapshot.docs,
        lines=snapshot.lines,
        stock=snapshot.stock,
        dead_letters=snapshot.dead_letters,
        quality=snapshot.quality,
    )
    if format == "markdown":
        data = {"format": "markdown", "markdown": report_to_markdown(report)}
    else:
        data = {"format": "json", "report": report.as_dict()}
    return ok_response(request_id=get_request_id(request), data=data)
