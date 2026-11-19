"""同步对账 / dry-run API（包 G）。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.repo.udm_store import MemoryUdmStore
from zzgate.services.sync_dry_run import run_sync_dry_run
from zzgate.services.sync_pipeline import SyncPipeline
from zzgate.services.sync_reconcile import (
    build_sync_reconcile_report,
    report_to_markdown,
)

router = APIRouter(prefix="/ops/sync", tags=["ops-sync"])

_ROOT = Path(__file__).resolve().parents[4]  # zzgate/
_DEFAULT_MAPPING = _ROOT / "config" / "mapping.gjp.example.yaml"
_DEFAULT_FIXTURE = _ROOT / "examples" / "gjp_mock_rows.json"

# 进程内演示 UDM（对账/预演共用）；测试可替换
_DEMO_STORE = MemoryUdmStore()


def get_demo_udm_store() -> MemoryUdmStore:
    return _DEMO_STORE


def reset_demo_udm_store() -> MemoryUdmStore:
    global _DEMO_STORE
    _DEMO_STORE = MemoryUdmStore()
    return _DEMO_STORE


def _mock_adapter(
    mapping: str | None = None,
    fixture: str | None = None,
) -> GjpSqlServerAdapter:
    mapping_path = Path(mapping) if mapping else _DEFAULT_MAPPING
    fixture_path = Path(fixture) if fixture else _DEFAULT_FIXTURE
    return GjpSqlServerAdapter(mapping_path, mock_fixture=fixture_path)


class ReconcileBody(BaseModel):
    tenant_id: str = Field(default="")
    seed_from_mock: bool = Field(
        default=True,
        description="若 UDM 为空则先用 mock 同步一次再对账（演示）",
    )
    mapping: str = ""
    fixture: str = ""


class DryRunBody(BaseModel):
    tenant_id: str = Field(default="")
    entity: str = Field(default="doc_header", pattern="^(doc_header|md_product|md_partner)$")
    mapping: str = ""
    fixture: str = ""
    sample_limit: int = Field(default=5, ge=1, le=50)


@router.post("/reconcile")
def sync_reconcile(
    body: ReconcileBody,
    request: Request,
    auth: HmacAuth,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict:
    tenant_id = (body.tenant_id or str(auth.tenant_id)).strip()
    adapter = _mock_adapter(body.mapping or None, body.fixture or None)
    store = get_demo_udm_store()
    if body.seed_from_mock and store.count("doc_header", tenant_id) == 0:
        SyncPipeline(adapter=adapter, store=store).run_entity(tenant_id, "doc_header")
    try:
        report = build_sync_reconcile_report(
            tenant_id=tenant_id,
            adapter=adapter,
            store=store,
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    data = report.as_dict()
    if format == "markdown":
        data = {**data, "markdown": report_to_markdown(report)}
    return ok_response(request_id=get_request_id(request), data=data)


@router.post("/dry-run")
def sync_dry_run(body: DryRunBody, request: Request, auth: HmacAuth) -> dict:
    tenant_id = (body.tenant_id or str(auth.tenant_id)).strip()
    adapter = _mock_adapter(body.mapping or None, body.fixture or None)
    result = run_sync_dry_run(
        adapter=adapter,
        tenant_id=tenant_id,
        entity=body.entity,
        store=get_demo_udm_store(),
        sample_limit=body.sample_limit,
    )
    return ok_response(request_id=get_request_id(request), data=result.as_dict())
