"""GET /api/v1/metrics — Prometheus 文本（包 H，免鉴权）。"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.metrics import bind_ops_providers, get_metrics_registry

router = APIRouter(tags=["metrics"])


@router.get("/metrics")
def metrics() -> Response:
    """Prometheus exposition format (text/plain; version=0.0.4).

    Auth: none（刮取探针；不含密钥）。
    """
    reg = bind_ops_providers(get_metrics_registry())
    body = reg.render_prometheus()
    return Response(
        content=body,
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@router.get("/metrics/json")
def metrics_json(request: Request) -> dict:
    """JSON 快照（调试用；同样免鉴权，不含密钥）。"""
    reg = bind_ops_providers(get_metrics_registry())
    return ok_response(request_id=get_request_id(request), data=reg.snapshot())
