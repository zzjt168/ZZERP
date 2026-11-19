"""经营日报骨架 API：确定性汇总 + 可选推送钩子。"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.biz_daily import (
    BIZ_DAILY_SELECT_SQL,
    DEFAULT_BIZ_DAILY_CRON,
    ArDaySample,
    BizDailySettings,
    MemoryBizDailySource,
    SalesDaySample,
    build_and_push_biz_daily,
    build_biz_daily_report,
    load_biz_daily_settings,
    write_biz_report,
)

router = APIRouter(prefix="/ops/biz-daily", tags=["ops-biz-daily"])


class BizDailyBuildBody(BaseModel):
    tenant_id: str
    report_date: str | None = None
    sales_fen: int = 0
    sales_doc_count: int = 0
    sales_qty_sum: float = 0.0
    ar_closing_fen: int = 0
    ar_overdue_fen: int = 0
    low_stock_count: int = 0
    push: bool = False
    endpoint_id: str | None = None
    schedule_cron: str = Field(default=DEFAULT_BIZ_DAILY_CRON)
    timezone: str = "Asia/Shanghai"
    enabled: bool = True


def _runtime_source(rt: Any) -> MemoryBizDailySource:
    src = getattr(rt, "biz_daily_source", None)
    if src is None:
        src = MemoryBizDailySource()
        rt.biz_daily_source = src
    return src


@router.get("/sql")
def biz_daily_sql_ref(request: Request, _auth: HmacAuth) -> dict:
    return ok_response(
        request_id=get_request_id(request),
        data={
            "sql": BIZ_DAILY_SELECT_SQL,
            "view": "zz.v_ai_biz_daily",
            "default_cron": DEFAULT_BIZ_DAILY_CRON,
        },
    )


@router.get("/schedule")
def biz_daily_schedule(request: Request, _auth: HmacAuth) -> dict:
    rt = get_ops_runtime()
    cfg = getattr(rt, "biz_daily_settings", None) or BizDailySettings()
    return ok_response(request_id=get_request_id(request), data=cfg.as_dict())


@router.get("", response_model=None)
def get_biz_daily(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str = Query(...),
    report_date: str | None = Query(default=None),
    fmt: str = Query(default="json"),
) -> dict | PlainTextResponse:
    rt = get_ops_runtime()
    src = _runtime_source(rt)
    cfg = getattr(rt, "biz_daily_settings", None) or BizDailySettings()
    report = build_biz_daily_report(
        tenant_id=tenant_id,
        source=src,
        report_date=report_date,
        settings=cfg,
    )
    rid = get_request_id(request)
    if fmt.lower() == "text":
        body = write_biz_report(report, path=None, fmt="text")
        return PlainTextResponse(
            content=body,
            media_type="text/plain; charset=utf-8",
            headers={"X-Request-ID": rid},
        )
    return ok_response(request_id=rid, data=report.as_dict())


@router.post("/build")
def build_biz_daily(body: BizDailyBuildBody, request: Request, _auth: HmacAuth) -> dict:
    rt = get_ops_runtime()
    day = date.fromisoformat(body.report_date) if body.report_date else None

    cfg = load_biz_daily_settings(
        {
            "enabled": body.enabled,
            "timezone": body.timezone,
            "schedule_cron": body.schedule_cron,
        }
    )
    rt.biz_daily_settings = cfg
    if day is None:
        day = datetime.now(ZoneInfo(cfg.timezone)).date() - timedelta(days=1)

    src = MemoryBizDailySource(
        sales=[
            SalesDaySample(
                tenant_id=body.tenant_id,
                biz_date=day,
                sales_fen=body.sales_fen,
                doc_count=body.sales_doc_count,
                qty_sum=body.sales_qty_sum,
            )
        ],
        ar=[
            ArDaySample(
                tenant_id=body.tenant_id,
                as_of_date=day,
                closing_fen=body.ar_closing_fen,
                overdue_fen=body.ar_overdue_fen,
            )
        ],
        low_stock_by_tenant={body.tenant_id: body.low_stock_count},
    )
    rt.biz_daily_source = src
    report, deliveries = build_and_push_biz_daily(
        tenant_id=body.tenant_id,
        source=src,
        dispatcher=rt.webhooks if body.push else None,
        report_date=day,
        settings=cfg,
        push=body.push,
        endpoint_id=body.endpoint_id,
    )
    return ok_response(
        request_id=get_request_id(request),
        data={
            "report": report.as_dict(),
            "deliveries": [d.as_dict() for d in deliveries],
            "pushed": bool(deliveries),
        },
    )
