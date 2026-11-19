"""配置漂移检测 API（必做包 R）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.config_drift import detect_config_drift, report_to_markdown

router = APIRouter(prefix="/ops/config-drift", tags=["ops-config-drift"])


class ConfigDriftBody(BaseModel):
    archive_path: str = Field(default="")


@router.get("")
def get_config_drift(
    request: Request,
    _auth: HmacAuth,
    format: str = Query("json", pattern="^(json|markdown)$"),
    archive_path: str = Query(""),
) -> dict:
    report = detect_config_drift(archive_path=archive_path or None)
    data = report.as_dict()
    if format == "markdown":
        data = {**data, "markdown": report_to_markdown(report)}
    return ok_response(request_id=get_request_id(request), data=data)


@router.post("")
def post_config_drift(
    body: ConfigDriftBody,
    request: Request,
    _auth: HmacAuth,
) -> dict:
    report = detect_config_drift(archive_path=body.archive_path or None)
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
