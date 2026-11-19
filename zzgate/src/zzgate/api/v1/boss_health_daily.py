"""老板白话健康日报 API（必做包 O）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.config import DEMO_TENANT_ID
from zzgate.services.boss_health_daily import (
    build_boss_health_daily,
    report_to_text,
)

router = APIRouter(prefix="/ops/boss-health-daily", tags=["boss-health-daily"])


class BossHealthBody(BaseModel):
    tenant_id: str = Field(default=DEMO_TENANT_ID)
    lag_seconds: float | None = Field(default=120.0)
    gap_count: int = Field(default=0, ge=0)
    dead_letter_open: int = Field(default=0, ge=0)
    missing_doc_nos: list[str] = Field(default_factory=list)


@router.get("", response_model=None)
def boss_health_daily_get(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str = Query(default=DEMO_TENANT_ID),
    lag_seconds: float | None = Query(default=120.0),
    gap_count: int = Query(default=0, ge=0),
    dead_letter_open: int = Query(default=0, ge=0),
    fmt: str = Query(default="text", pattern="^(json|text)$"),
) -> dict | PlainTextResponse:
    report = build_boss_health_daily(
        tenant_id=tenant_id,
        lag_seconds=lag_seconds,
        gap_count=gap_count,
        dead_letter_open=dead_letter_open,
    )
    if fmt == "text":
        return PlainTextResponse(
            report_to_text(report),
            media_type="text/plain; charset=utf-8",
            headers={"X-Request-ID": get_request_id(request)},
        )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())


@router.post("", response_model=None)
def boss_health_daily_post(
    request: Request,
    body: BossHealthBody,
    _auth: HmacAuth,
    fmt: str = Query(default="json", pattern="^(json|text)$"),
) -> dict | PlainTextResponse:
    report = build_boss_health_daily(
        tenant_id=body.tenant_id,
        lag_seconds=body.lag_seconds,
        gap_count=body.gap_count,
        dead_letter_open=body.dead_letter_open,
        missing_doc_nos=body.missing_doc_nos,
    )
    if fmt == "text":
        return PlainTextResponse(
            report_to_text(report),
            media_type="text/plain; charset=utf-8",
            headers={"X-Request-ID": get_request_id(request)},
        )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
