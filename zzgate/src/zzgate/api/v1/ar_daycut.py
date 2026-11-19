"""应收日切快照 API（必做包 J）。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.ar_daycut import (
    freeze_ar_daycut_from_fixture,
    get_ar_daycut_store,
    recall_ar_daycut,
    snapshot_to_markdown,
)

router = APIRouter(prefix="/ops/ar-daycut", tags=["ops-ar-daycut"])

_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_FIXTURE = _ROOT / "examples" / "ar_aging_fixture.json"


class FreezeBody(BaseModel):
    tenant_id: str = Field(default="")
    as_of: str = Field(default="", description="YYYY-MM-DD；空则用 fixture as_of")
    fixture: str = Field(default="", description="账龄 fixture 路径")
    force: bool = Field(default=False, description="同日已冻结时是否覆盖")


@router.post("/freeze")
def ar_daycut_freeze(
    body: FreezeBody,
    request: Request,
    auth: HmacAuth,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict:
    tenant_id = (body.tenant_id or str(auth.tenant_id)).strip()
    fixture = Path(body.fixture) if body.fixture.strip() else _DEFAULT_FIXTURE
    if not fixture.is_file():
        raise HTTPException(status_code=400, detail=f"fixture not found: {fixture}")
    try:
        result = freeze_ar_daycut_from_fixture(
            tenant_id=tenant_id,
            fixture_path=fixture,
            store=get_ar_daycut_store(),
            force=body.force,
            as_of=body.as_of.strip() or None,
        )
    except (TypeError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    data = result.as_dict()
    if format == "markdown":
        data = {**data, "markdown": snapshot_to_markdown(result.snapshot)}
    return ok_response(request_id=get_request_id(request), data=data)


@router.get("/recall")
def ar_daycut_recall(
    request: Request,
    auth: HmacAuth,
    as_of: str = Query(..., description="YYYY-MM-DD"),
    tenant_id: str = Query(default=""),
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict:
    tid = (tenant_id or str(auth.tenant_id)).strip()
    snap = recall_ar_daycut(tenant_id=tid, as_of=as_of, store=get_ar_daycut_store())
    if snap is None:
        raise HTTPException(status_code=404, detail=f"no daycut snapshot for {as_of}")
    data = snap.as_dict()
    if format == "markdown":
        data = {**data, "markdown": snapshot_to_markdown(snap)}
    return ok_response(request_id=get_request_id(request), data=data)


@router.get("/dates")
def ar_daycut_dates(request: Request, auth: HmacAuth, tenant_id: str = Query(default="")) -> dict:
    tid = (tenant_id or str(auth.tenant_id)).strip()
    dates = get_ar_daycut_store().list_dates(tid)
    return ok_response(
        request_id=get_request_id(request),
        data={"tenant_id": tid, "dates": dates, "count": len(dates)},
    )
