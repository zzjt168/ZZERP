"""演示租户一键刷新种子 API（必做包 X）：只写演示库。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.demo_seed_refresh import (
    DemoSeedGuardError,
    refresh_demo_seed,
)

router = APIRouter(prefix="/ops/demo", tags=["ops-demo-seed"])

_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_OUT = _ROOT / "examples" / "demo_tenant_pack.json"


class RefreshSeedBody(BaseModel):
    out_path: str | None = Field(
        default=None,
        description="写出 JSON 包路径；空则默认 examples/demo_tenant_pack.json",
    )
    include_quality_issues: bool = True
    refresh_readonly: bool = True
    write_postgres: bool = Field(
        default=False,
        description="写 PG 需 ZZ_DB_URL 指向演示库；生产一律拒绝",
    )


@router.post("/refresh-seed")
def refresh_demo_seed_api(
    body: RefreshSeedBody,
    request: Request,
    _auth: HmacAuth,
) -> dict:
    out = Path(body.out_path) if body.out_path else _DEFAULT_OUT
    try:
        result = refresh_demo_seed(
            out_path=out,
            include_quality_issues=body.include_quality_issues,
            refresh_readonly=body.refresh_readonly,
            write_postgres=body.write_postgres,
            engine=None,
        )
    except DemoSeedGuardError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from None
    return ok_response(request_id=get_request_id(request), data=result.as_dict())
