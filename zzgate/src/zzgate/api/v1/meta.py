"""GET /api/v1/meta and /api/v1/meta/schema —口径字典 (HMAC)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from zzgate import __version__
from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.metric_schema import build_meta_info, build_metric_schema

router = APIRouter(tags=["meta"])


@router.get("/meta")
def get_meta(request: Request, _auth: HmacAuth) -> dict:
    data = build_meta_info(version=__version__)
    return ok_response(request_id=get_request_id(request), data=data)


@router.get("/meta/schema")
def get_meta_schema(request: Request, _auth: HmacAuth) -> dict:
    """Machine-readable field/metric口径字典 + metric_schema_version."""
    data = build_metric_schema()
    return ok_response(request_id=get_request_id(request), data=data)
