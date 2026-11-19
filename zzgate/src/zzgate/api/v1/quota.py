"""租户配额与限流看板 API（必做包 K）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.quota_board import build_quota_board

router = APIRouter(prefix="/ops", tags=["ops-quota"])


@router.get("/quota")
def quota_board(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(
        None,
        description="可选；默认当前鉴权租户。传 all 看进程内全部",
    ),
) -> dict:
    """QPS / 日调用 / 超限计数看板（旁路只读）。"""
    if tenant_id and tenant_id.strip().lower() == "all":
        board = build_quota_board(tenant_id=None)
    else:
        tid = (tenant_id or "").strip() or str(auth.tenant_id)
        board = build_quota_board(tenant_id=tid)
    return ok_response(request_id=get_request_id(request), data=board)
