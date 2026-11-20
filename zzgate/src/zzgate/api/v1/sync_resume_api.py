"""POST /api/v1/sync/resume — 一键补跑（HMAC · 包 AH · 精髓 #4）。

与包 P ``/api/v1/ops/sync/resume`` 同引擎；本入口挂在同步健康日报 CTA 上。
旁路只读复制；不写原 ERP。
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.api.v1.sync_ops import get_demo_udm_store
from zzgate.repo.udm_store import MemorySyncStateStore
from zzgate.services.sync_pipeline import SyncPipeline
from zzgate.services.sync_resume import (
    DEFAULT_SYNC_ENTITIES,
    reset_resume_store,
    run_sync_with_resume,
)

router = APIRouter(prefix="/sync", tags=["sync-resume"])

_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_MAPPING = _ROOT / "config" / "mapping.gjp.example.yaml"
_DEFAULT_FIXTURE = _ROOT / "examples" / "gjp_mock_rows.json"


class SyncResumeBody(BaseModel):
    tenant_id: str = Field(default="")
    resume: bool = Field(default=True, description="按检查点续跑；false 则新开 run")
    entities: list[str] = Field(default_factory=list)
    mapping: str = ""
    fixture: str = ""
    seed_from_mock: bool = Field(default=True)


def _mock_adapter(mapping: str | None = None, fixture: str | None = None) -> GjpSqlServerAdapter:
    mapping_path = Path(mapping) if mapping else _DEFAULT_MAPPING
    fixture_path = Path(fixture) if fixture else _DEFAULT_FIXTURE
    return GjpSqlServerAdapter(mapping_path, mock_fixture=fixture_path)


@router.post("/resume")
def sync_resume_one_click(
    body: SyncResumeBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    """一键补跑：失败当天点一下续跑（找数据 · 精髓 #4）。"""
    tenant_id = (body.tenant_id or str(auth.tenant_id)).strip()
    adapter = _mock_adapter(body.mapping or None, body.fixture or None)
    store = get_demo_udm_store()
    sync_state = MemorySyncStateStore()
    pipe = SyncPipeline(adapter=adapter, store=store, sync_state=sync_state)
    ents = body.entities or list(DEFAULT_SYNC_ENTITIES)
    if body.seed_from_mock and not body.resume:
        reset_resume_store()
    result = run_sync_with_resume(
        pipeline=pipe,
        tenant_id=tenant_id,
        entities=ents,
        resume=body.resume,
        sync_state=sync_state,
    )
    payload = result.as_dict()
    payload["one_click"] = True
    payload["writes_source_erp"] = False
    payload["readonly_source"] = True
    payload["note"] = "一键补跑（包 AH）；旁路只读复制进泽众，不写原 ERP"
    return ok_response(request_id=get_request_id(request), data=payload)
