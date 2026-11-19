"""变更回滚手册 API（必做包 R）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.rollback_handbook import (
    build_rollback_handbook,
    handbook_to_markdown,
)

router = APIRouter(prefix="/ops/rollback-handbook", tags=["ops-rollback-handbook"])


class RollbackBody(BaseModel):
    migration_limit: int = Field(default=5, ge=1, le=30)
    archive_path: str = ""


@router.get("", response_model=None)
def get_handbook(
    request: Request,
    _auth: HmacAuth,
    format: str = Query("json", pattern="^(json|markdown)$"),
    migration_limit: int = Query(5, ge=1, le=30),
):
    book = build_rollback_handbook(migration_limit=migration_limit)
    if format == "markdown":
        return PlainTextResponse(
            handbook_to_markdown(book),
            media_type="text/markdown; charset=utf-8",
        )
    return ok_response(request_id=get_request_id(request), data=book.as_dict())


@router.post("/generate", response_model=None)
def generate_handbook(
    body: RollbackBody,
    request: Request,
    _auth: HmacAuth,
    format: str = Query("json", pattern="^(json|markdown)$"),
):
    book = build_rollback_handbook(
        migration_limit=body.migration_limit,
        archive_path=body.archive_path or None,
    )
    if format == "markdown":
        return PlainTextResponse(
            handbook_to_markdown(book),
            media_type="text/markdown; charset=utf-8",
        )
    return ok_response(request_id=get_request_id(request), data=book.as_dict())
