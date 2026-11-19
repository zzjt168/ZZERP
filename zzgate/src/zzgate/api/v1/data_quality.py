"""数据质量加深 API（必做包 N）：分位一致性 / UDM 自洽 / 主数据审计。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.amount_consistency import (
    build_amount_consistency_report,
    demo_amount_fixture,
    report_to_markdown as amount_md,
)
from zzgate.services.master_data_audit import (
    demo_master_snapshots,
    emit_master_data_changes,
    report_to_markdown as md_audit_md,
)
from zzgate.services.udm_integrity import (
    build_udm_integrity_report,
    demo_integrity_fixture,
    report_to_markdown as integrity_md,
)

router = APIRouter(prefix="/ops/quality", tags=["ops-quality"])


class SnapshotBody(BaseModel):
    tenant_id: str = Field(default="")
    headers: list[dict[str, Any]] = Field(default_factory=list)
    lines: list[dict[str, Any]] = Field(default_factory=list)
    use_demo: bool = Field(
        default=False,
        description="为 true 时忽略 headers/lines，改用内置异常演示快照",
    )


class MasterAuditBody(BaseModel):
    tenant_id: str = Field(default="")
    entity: str = Field(default="md_product", pattern="^(md_product|md_partner)$")
    before: list[dict[str, Any]] = Field(default_factory=list)
    after: list[dict[str, Any]] = Field(default_factory=list)
    use_demo: bool = Field(
        default=False,
        description="为 true 时使用内置商品/往来演示前后快照",
    )


@router.post("/amount-consistency", response_model=None)
def amount_consistency(
    body: SnapshotBody,
    request: Request,
    auth: HmacAuth,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict | PlainTextResponse:
    tenant_id = (body.tenant_id or str(auth.tenant_id)).strip()
    headers, lines = body.headers, body.lines
    if body.use_demo or (not headers and not lines):
        headers, lines = demo_amount_fixture(tenant_id=tenant_id)
    report = build_amount_consistency_report(
        tenant_id=tenant_id, headers=headers, lines=lines
    )
    rid = get_request_id(request)
    if format == "markdown":
        return PlainTextResponse(
            content=amount_md(report),
            media_type="text/markdown; charset=utf-8",
            headers={"X-Request-ID": rid},
        )
    return ok_response(request_id=rid, data=report.as_dict())


@router.post("/udm-integrity", response_model=None)
def udm_integrity(
    body: SnapshotBody,
    request: Request,
    auth: HmacAuth,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict | PlainTextResponse:
    tenant_id = (body.tenant_id or str(auth.tenant_id)).strip()
    headers, lines = body.headers, body.lines
    if body.use_demo or (not headers and not lines):
        headers, lines = demo_integrity_fixture(tenant_id=tenant_id)
    report = build_udm_integrity_report(
        tenant_id=tenant_id, headers=headers, lines=lines
    )
    rid = get_request_id(request)
    if format == "markdown":
        return PlainTextResponse(
            content=integrity_md(report),
            media_type="text/markdown; charset=utf-8",
            headers={"X-Request-ID": rid},
        )
    return ok_response(request_id=rid, data=report.as_dict())


@router.post("/master-data-audit", response_model=None)
def master_data_audit(
    body: MasterAuditBody,
    request: Request,
    auth: HmacAuth,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict | PlainTextResponse:
    tenant_id = (body.tenant_id or str(auth.tenant_id)).strip()
    rid = get_request_id(request)
    before, after = body.before, body.after
    entity = body.entity
    if body.use_demo or (not before and not after):
        pb, pa, kb, ka = demo_master_snapshots(tenant_id=tenant_id)
        if entity == "md_partner":
            before, after = kb, ka
        else:
            before, after = pb, pa
            entity = "md_product"
    try:
        report = emit_master_data_changes(
            tenant_id=tenant_id,
            entity=entity,
            before_rows=before,
            after_rows=after,
            sink=get_ops_runtime().audit,
            actor=str(auth.api_key or "api"),
            request_id=rid,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if format == "markdown":
        return PlainTextResponse(
            content=md_audit_md(report),
            media_type="text/markdown; charset=utf-8",
            headers={"X-Request-ID": rid},
        )
    return ok_response(request_id=rid, data=report.as_dict())
