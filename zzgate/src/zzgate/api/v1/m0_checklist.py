"""客户接入 M0 自检清单 API（包 F）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.m0_checklist import (
    M0_ITEMS,
    build_m0_checklist_report,
    report_to_markdown,
)

router = APIRouter(prefix="/ops/m0-checklist", tags=["ops-m0"])


class M0ChecklistBody(BaseModel):
    tenant_code: str = "demo-tenant"
    checked_ids: list[str] = Field(default_factory=list)
    notes: dict[str, str] = Field(default_factory=dict)
    checked_map: dict[str, bool] | None = None


@router.get("/items")
def list_m0_items(request: Request, _auth: HmacAuth) -> dict:
    return ok_response(
        request_id=get_request_id(request),
        data={"items": list(M0_ITEMS), "count": len(M0_ITEMS)},
    )


@router.post("/report")
def m0_report(
    body: M0ChecklistBody,
    request: Request,
    _auth: HmacAuth,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict:
    try:
        report = build_m0_checklist_report(
            tenant_code=body.tenant_code,
            checked_ids=body.checked_ids,
            notes=body.notes,
            checked_map=body.checked_map,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    data = report.as_dict()
    if format == "markdown":
        data = {**data, "markdown": report_to_markdown(report)}
    return ok_response(request_id=get_request_id(request), data=data)
