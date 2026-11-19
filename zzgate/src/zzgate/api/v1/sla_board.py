"""SLA 达标看板 API（包 U）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.metrics import get_metrics_registry
from zzgate.services.request_log import get_request_log_store
from zzgate.services.sla_board import (
    DEFAULT_API_AVAILABILITY_TARGET,
    DEFAULT_SYNC_LAG_SLA_SECONDS,
    MemoryRequestSampleStore,
    SlaThresholds,
    build_sla_board,
)

router = APIRouter(prefix="/ops/sla-board", tags=["ops-sla-board"])


def _request_samples_from_logs(tenant_id: str | None) -> MemoryRequestSampleStore:
    store = MemoryRequestSampleStore()
    for rec in get_request_log_store().query(tenant_id=tenant_id, limit=5000):
        store.add(
            status_code=rec.status_code,
            tenant_id=rec.tenant_id,
            business_code=rec.business_code,
            path=rec.path,
        )
    return store


@router.get("", response_model=None)
def get_sla_board(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str | None = Query(default=None),
    report_date: str | None = Query(default=None),
    sync_lag_seconds: float | None = Query(default=None),
    format: str = Query(default="json", pattern="^(json|markdown)$"),
    sync_lag_target: int = Query(default=DEFAULT_SYNC_LAG_SLA_SECONDS, ge=1),
    api_availability_target: float = Query(
        default=DEFAULT_API_AVAILABILITY_TARGET, gt=0.0, le=1.0
    ),
) -> dict | PlainTextResponse:
    rt = get_ops_runtime()
    thr = SlaThresholds(
        sync_lag_seconds=sync_lag_target,
        api_availability_target=api_availability_target,
    )
    samples = _request_samples_from_logs(tenant_id)

    # 显式 lag > sync_stats 样本 > metrics 仪表
    lag_override: float | None = sync_lag_seconds
    use_stats = bool(rt.sync_stats.samples) and sync_lag_seconds is None
    if lag_override is None and not use_stats:
        lag_override = float(get_metrics_registry().snapshot().get("sync_lag_seconds") or 0.0)

    board = build_sla_board(
        sync_stats=rt.sync_stats if use_stats else None,
        request_samples=samples,
        tenant_id=tenant_id,
        report_date=report_date,
        thresholds=thr,
        sync_lag_seconds=None if use_stats else lag_override,
    )

    if format == "markdown":
        return PlainTextResponse(
            board.to_markdown(),
            media_type="text/markdown; charset=utf-8",
        )
    return ok_response(request_id=get_request_id(request), data=board.as_dict())
