"""管家婆字段映射向导：探测报告 → 映射配置校验（包 F）.

流程：GjpProbe 报告 + mapping YAML → 检查实体源表 / 源字段是否存在。
无真实客户库；样例见 examples/gjp_mock_schema.json。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from zzgate.adapters.gjp_probe import GjpProbe, ProbeReport
from zzgate.adapters.mapping import (
    MappingConfig,
    MappingValidationError,
    load_mapping_dict,
    load_mapping_file,
)

__all__ = [
    "MappingWizardIssue",
    "MappingWizardReport",
    "validate_mapping_against_probe",
    "run_mapping_wizard",
]


@dataclass
class MappingWizardIssue:
    level: str  # error | warning
    code: str
    message: str
    entity: str | None = None
    field: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "code": self.code,
            "message": self.message,
            "entity": self.entity,
            "field": self.field,
        }


@dataclass
class MappingWizardReport:
    ok: bool
    adapter_type: str
    probe_source: str
    entity_count: int
    issues: list[MappingWizardIssue] = field(default_factory=list)
    checked_tables: list[str] = field(default_factory=list)
    checked_fields: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "adapter_type": self.adapter_type,
            "probe_source": self.probe_source,
            "entity_count": self.entity_count,
            "checked_tables": self.checked_tables,
            "checked_fields": self.checked_fields,
            "issue_count": len(self.issues),
            "error_count": sum(1 for i in self.issues if i.level == "error"),
            "issues": [i.as_dict() for i in self.issues],
        }

    def to_text(self) -> str:
        status = "PASS" if self.ok else "FAIL"
        lines = [
            f"Mapping wizard · {status}",
            f"adapter={self.adapter_type} · probe={self.probe_source}",
            f"entities={self.entity_count} · fields_checked={self.checked_fields}",
            "",
        ]
        if not self.issues:
            lines.append("No issues.")
        else:
            for iss in self.issues:
                loc = ""
                if iss.entity:
                    loc = f" [{iss.entity}"
                    if iss.field:
                        loc += f".{iss.field}"
                    loc += "]"
                lines.append(f"- ({iss.level}) {iss.code}{loc}: {iss.message}")
        return "\n".join(lines) + "\n"


def _table_columns(probe: ProbeReport) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for t in probe.tables:
        out[t.table_name] = {c.name for c in t.columns}
    return out


def validate_mapping_against_probe(
    mapping: MappingConfig,
    probe: ProbeReport,
) -> MappingWizardReport:
    """Cross-check mapping entity sources/fields against probe tables/columns."""
    issues: list[MappingWizardIssue] = []
    tables = _table_columns(probe)
    checked_fields = 0
    checked_tables: list[str] = []

    for name, entity in mapping.entities.items():
        source = (entity.source or "").strip()
        if not source:
            issues.append(
                MappingWizardIssue(
                    level="error",
                    code="missing_source",
                    message="entity source table is empty",
                    entity=name,
                )
            )
            continue
        checked_tables.append(source)
        if source not in tables:
            issues.append(
                MappingWizardIssue(
                    level="error",
                    code="unknown_table",
                    message=f"source table '{source}' not found in probe report",
                    entity=name,
                )
            )
            continue
        cols = tables[source]
        for fm in entity.fields:
            checked_fields += 1
            src_col = (fm.source or "").strip()
            if not src_col:
                issues.append(
                    MappingWizardIssue(
                        level="error",
                        code="missing_column",
                        message="field source column is empty",
                        entity=name,
                        field=fm.target,
                    )
                )
                continue
            if src_col not in cols:
                issues.append(
                    MappingWizardIssue(
                        level="error",
                        code="unknown_column",
                        message=(
                            f"column '{src_col}' not in probe table '{source}' "
                            f"(have: {', '.join(sorted(cols)) or '∅'})"
                        ),
                        entity=name,
                        field=fm.target,
                    )
                )

    if mapping.adapter_type not in {"gjp", "csv", "zz_native"}:
        issues.append(
            MappingWizardIssue(
                level="warning",
                code="adapter_hint",
                message=f"unusual adapter_type '{mapping.adapter_type}'",
            )
        )

    errors = [i for i in issues if i.level == "error"]
    return MappingWizardReport(
        ok=len(errors) == 0,
        adapter_type=mapping.adapter_type,
        probe_source=probe.source,
        entity_count=len(mapping.entities),
        issues=issues,
        checked_tables=sorted(set(checked_tables)),
        checked_fields=checked_fields,
    )


def run_mapping_wizard(
    *,
    mapping_path: Path | str | None = None,
    mapping_dict: dict[str, Any] | None = None,
    probe_path: Path | str | None = None,
    probe: ProbeReport | None = None,
) -> MappingWizardReport:
    """Load mapping + probe and validate. Structural errors become wizard issues."""
    try:
        if mapping_dict is not None:
            mapping = load_mapping_dict(mapping_dict)
        elif mapping_path is not None:
            mapping = load_mapping_file(mapping_path)
        else:
            raise MappingValidationError(["mapping_path or mapping_dict required"])
    except MappingValidationError as exc:
        return MappingWizardReport(
            ok=False,
            adapter_type=str((mapping_dict or {}).get("adapter_type") or "unknown"),
            probe_source="n/a",
            entity_count=0,
            issues=[
                MappingWizardIssue(
                    level="error",
                    code="mapping_structure",
                    message=err,
                )
                for err in exc.errors
            ],
        )

    if probe is None:
        if probe_path is None:
            raise ValueError("probe or probe_path required")
        probe = GjpProbe.from_json_file(probe_path).probe()

    return validate_mapping_against_probe(mapping, probe)
