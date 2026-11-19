"""合规保留策略执行报告 API（包 U）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.retention_cleanup import (
    DEFAULT_AUDIT_RETENTION_DAYS,
    DEFAULT_DEAD_LETTER_RETENTION_DAYS,
    RetentionSettings,
)
from zzgate.services.retention_report import build_retention_policy_report

router = APIRouter(prefix="/ops/retention-report", tags=["ops-retention-report"])


class RetentionReportBody(BaseModel):
    audit_days: int = Field(default=DEFAULT_AUDIT_RETENTION_DAYS, ge=1)
    dead_letter_days: int = Field(default=DEFAULT_DEAD_LETTER_RETENTION_DAYS, ge=1)
    apply: bool = Field(default=False, description="true 才真正删除；默认预览")


def _build(
    *,
    audit_days: int,
    dead_letter_days: int,
    apply: bool,
):
    rt = get_ops_runtime()
    settings = RetentionSettings(
        audit_days=audit_days,
        dead_letter_days=dead_letter_days,
        dry_run=not apply,
    )
    return build_retention_policy_report(
        audit_store=rt.audit,
        dead_letter_store=rt.dead_letters,
        settings=settings,
        dry_run=not apply,
    )


@router.get("", response_model=None)
def get_retention_report(
    request: Request,
    _auth: HmacAuth,
    audit_days: int = Query(default=DEFAULT_AUDIT_RETENTION_DAYS, ge=1),
    dead_letter_days: int = Query(default=DEFAULT_DEAD_LETTER_RETENTION_DAYS, ge=1),
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict | PlainTextResponse:
    """默认 dry-run 预览清理结果 → 合规报告。"""
    report = _build(
        audit_days=audit_days,
        dead_letter_days=dead_letter_days,
        apply=False,
    )
    if format == "markdown":
        return PlainTextResponse(
            report.to_markdown(),
            media_type="text/markdown; charset=utf-8",
        )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())


@router.post("/run", response_model=None)
def run_retention_report(
    body: RetentionReportBody,
    request: Request,
    _auth: HmacAuth,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict | PlainTextResponse:
    report = _build(
        audit_days=body.audit_days,
        dead_letter_days=body.dead_letter_days,
        apply=body.apply,
    )
    if format == "markdown":
        return PlainTextResponse(
            report.to_markdown(),
            media_type="text/markdown; charset=utf-8",
        )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
