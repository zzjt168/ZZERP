"""管家婆字段映射向导 API（包 F）。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from zzgate.adapters.gjp_probe import GjpProbe, ProbeReport, TableReport, ColumnInfo
from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.mapping_wizard import run_mapping_wizard

router = APIRouter(prefix="/ops/mapping", tags=["ops-mapping"])


class ProbeColumnIn(BaseModel):
    name: str
    data_type: str = "unknown"
    nullable: bool = True


class ProbeTableIn(BaseModel):
    table_name: str
    row_count: int = 0
    columns: list[ProbeColumnIn] = Field(default_factory=list)


class ProbeIn(BaseModel):
    source: str = "inline"
    adapter_hint: str = "gjp"
    tables: list[ProbeTableIn] = Field(default_factory=list)


class ValidateMappingBody(BaseModel):
    mapping: dict[str, Any]
    probe: ProbeIn | None = None
    probe_catalog: dict[str, Any] | None = None


def _probe_from_body(body: ValidateMappingBody) -> ProbeReport:
    if body.probe is not None:
        tables = [
            TableReport(
                table_name=t.table_name,
                row_count=t.row_count,
                columns=[
                    ColumnInfo(name=c.name, data_type=c.data_type, nullable=c.nullable)
                    for c in t.columns
                ],
            )
            for t in body.probe.tables
        ]
        return ProbeReport(
            source=body.probe.source,
            adapter_hint=body.probe.adapter_hint,
            tables=tables,
        )
    if body.probe_catalog is not None:
        return GjpProbe(catalog=body.probe_catalog).probe()
    raise HTTPException(status_code=400, detail="probe or probe_catalog required")


@router.post("/validate")
def validate_mapping(body: ValidateMappingBody, request: Request, _auth: HmacAuth) -> dict:
    probe = _probe_from_body(body)
    report = run_mapping_wizard(mapping_dict=body.mapping, probe=probe)
    return ok_response(
        request_id=get_request_id(request),
        data=report.as_dict(),
    )
