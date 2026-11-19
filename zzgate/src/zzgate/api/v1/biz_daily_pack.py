"""经营日报数据包 API（必做包 X）：销售额/收款/库存告警聚合。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.biz_daily_pack import (
    MemoryBizDailyPackSource,
    build_biz_daily_pack,
    demo_pack_source,
)

router = APIRouter(prefix="/ops/biz-daily-pack", tags=["ops-biz-daily-pack"])


def _pack_source(rt: object) -> MemoryBizDailyPackSource:
    src = getattr(rt, "biz_daily_pack_source", None)
    if src is None:
        src = demo_pack_source(tenant_id="t1")
        setattr(rt, "biz_daily_pack_source", src)
    return src  # type: ignore[return-value]


@router.get("")
def get_biz_daily_pack(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str = Query(...),
    report_date: str | None = Query(default=None),
    seed_demo: bool = Query(
        default=False,
        description="无进程内源时注入虚构演示数据",
    ),
    alert_limit: int = Query(default=50, ge=0, le=200),
) -> dict:
    rt = get_ops_runtime()
    if seed_demo:
        day = date.fromisoformat(report_date) if report_date else date(2026, 11, 18)
        src = demo_pack_source(tenant_id=tenant_id, report_date=day)
        setattr(rt, "biz_daily_pack_source", src)
    else:
        src = _pack_source(rt)
    pack = build_biz_daily_pack(
        tenant_id=tenant_id,
        source=src,
        report_date=report_date,
        alert_limit=alert_limit,
    )
    return ok_response(request_id=get_request_id(request), data=pack.as_dict())
