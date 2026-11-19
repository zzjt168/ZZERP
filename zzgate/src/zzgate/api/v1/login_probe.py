"""租户只读模拟登录探针 API（必做包 R）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.login_probe import (
    report_to_markdown,
    run_login_probe,
)

router = APIRouter(prefix="/ops/login-probe", tags=["ops-login-probe"])


class LoginProbeBody(BaseModel):
    protected_path: str = Field(default="/api/v1/meta")
    tenant_id: str = ""


@router.get("")
def get_login_probe(
    request: Request,
    _auth: HmacAuth,
    format: str = Query("json", pattern="^(json|markdown|text)$"),
    protected_path: str = Query("/api/v1/meta"),
) -> dict:
    report = run_login_probe(protected_path=protected_path)
    data = report.as_dict()
    if format == "markdown":
        data = {**data, "markdown": report_to_markdown(report)}
    return ok_response(request_id=get_request_id(request), data=data)


@router.post("")
def post_login_probe(
    body: LoginProbeBody,
    request: Request,
    _auth: HmacAuth,
) -> dict:
    report = run_login_probe(
        tenant_id=body.tenant_id or None,
        protected_path=body.protected_path or "/api/v1/meta",
    )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
