"""同步状态看板 API：上次成功、延迟、死信数。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.sync_status import build_sync_status_board

router = APIRouter(prefix="/ops", tags=["ops-sync-status"])


@router.get("/sync-status")
def sync_status_board(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str = Query(...),
) -> dict:
    rt = get_ops_runtime()
    board = build_sync_status_board(
        tenant_id=tenant_id,
        sync_log=rt.sync_log,
        dead_letters=rt.dead_letters,
    )
    return ok_response(request_id=get_request_id(request), data=board.as_dict())
