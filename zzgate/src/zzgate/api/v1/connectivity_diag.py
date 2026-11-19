"""客户侧连通性诊断 API（必做包 M）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.config import load_settings
from zzgate.core.demo_credentials import DEMO_TENANT_ID
from zzgate.services.connectivity_diag import (
    report_to_markdown,
    run_connectivity_diag,
)

router = APIRouter(prefix="/ops/connectivity-diag", tags=["ops-connectivity-diag"])


class DiagBody(BaseModel):
    tenant_id: str = ""
    mapping: str = ""
    probe: str = ""
    lag_seconds: float | None = Field(default=None)
    gap_count: int | None = Field(default=None)


@router.get("")
def get_diag(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str = Query(""),
    format: str = Query("json", pattern="^(json|markdown|text)$"),
    lag_seconds: float | None = Query(None),
    gap_count: int | None = Query(None),
) -> dict:
    tid = tenant_id or str(DEMO_TENANT_ID)
    rt = get_ops_runtime()
    report = run_connectivity_diag(
        tenant_id=tid,
        settings=load_settings(),
        sync_log=rt.sync_log,
        dead_letters=rt.dead_letters,
        lag_seconds=lag_seconds,
        gap_count=gap_count,
    )
    data = report.as_dict()
    if format == "markdown":
        data = {**data, "markdown": report_to_markdown(report)}
    return ok_response(request_id=get_request_id(request), data=data)


@router.post("")
def post_diag(
    body: DiagBody,
    request: Request,
    _auth: HmacAuth,
) -> dict:
    tid = body.tenant_id or str(DEMO_TENANT_ID)
    rt = get_ops_runtime()
    report = run_connectivity_diag(
        tenant_id=tid,
        settings=load_settings(),
        mapping_path=body.mapping or None,
        probe_path=body.probe or None,
        sync_log=rt.sync_log,
        dead_letters=rt.dead_letters,
        lag_seconds=body.lag_seconds,
        gap_count=body.gap_count,
    )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
