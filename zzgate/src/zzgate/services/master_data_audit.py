"""主数据变更审计（必做包 N / 第 6 项）。

对商品 / 往来单位做字段级 diff，写入 append-only 审计日志（``md.change``）。
旁路只读对比快照；不写源 ERP；无真实密钥；脱敏跳过 phone/secret 类明文。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from zzgate.services.audit import (
    AUDIT_EVENT_TYPES,
    AuditEvent,
    AuditSink,
    MemoryAuditSink,
    get_audit_sink,
)

__all__ = [
    "MD_CHANGE_EVENT",
    "MD_PRODUCT_FIELDS",
    "MD_PARTNER_FIELDS",
    "FieldDiff",
    "MasterDataChange",
    "MasterDataAuditReport",
    "diff_master_rows",
    "emit_master_data_changes",
    "demo_master_snapshots",
    "report_to_json",
    "report_to_markdown",
]

MD_CHANGE_EVENT = "md.change"

MD_PRODUCT_FIELDS: tuple[str, ...] = (
    "name",
    "barcode",
    "uom",
    "category",
    "unit_cost_fen",
    "list_price_fen",
    "is_active",
    "source_ref",
)

MD_PARTNER_FIELDS: tuple[str, ...] = (
    "name",
    "partner_role",
    "phone_masked",
    "credit_limit_fen",
    "is_active",
    "source_ref",
)

_KEY_BY_ENTITY = {
    "md_product": "sku_code",
    "md_partner": "partner_code",
}

_FIELDS_BY_ENTITY = {
    "md_product": MD_PRODUCT_FIELDS,
    "md_partner": MD_PARTNER_FIELDS,
}

_SENSITIVE_HINTS = ("phone", "secret", "password", "dsn", "key", "token")


@dataclass
class FieldDiff:
    field: str
    before: Any
    after: Any

    def as_dict(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "before": self.before,
            "after": self.after,
        }


@dataclass
class MasterDataChange:
    entity: str
    key: str
    change: str  # created | updated | deleted
    fields: list[FieldDiff] = field(default_factory=list)
    audit_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "entity": self.entity,
            "key": self.key,
            "change": self.change,
            "fields": [f.as_dict() for f in self.fields],
            "audit_id": self.audit_id,
        }


@dataclass
class MasterDataAuditReport:
    tenant_id: str
    changes: list[MasterDataChange] = field(default_factory=list)
    emitted: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "master_data_audit",
            "tenant_id": self.tenant_id,
            "change_count": len(self.changes),
            "emitted": self.emitted,
            "changes": [c.as_dict() for c in self.changes],
        }


def _redact(field: str, value: Any) -> Any:
    fl = field.lower()
    if any(h in fl for h in _SENSITIVE_HINTS) and field != "phone_masked":
        if value in (None, ""):
            return value
        return "***"
    return value


def _index(rows: Sequence[Mapping[str, Any]], key_field: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        raw = row.get(key_field)
        if raw is None or str(raw).strip() == "":
            continue
        out[str(raw).strip()] = dict(row)
    return out


def diff_master_rows(
    entity: str,
    before_rows: Sequence[Mapping[str, Any]],
    after_rows: Sequence[Mapping[str, Any]],
) -> list[MasterDataChange]:
    """字段级 diff：created / updated / deleted。"""
    if entity not in _KEY_BY_ENTITY:
        raise ValueError(f"unsupported entity: {entity!r}; expected md_product|md_partner")
    key_field = _KEY_BY_ENTITY[entity]
    fields = _FIELDS_BY_ENTITY[entity]
    before = _index(before_rows, key_field)
    after = _index(after_rows, key_field)
    changes: list[MasterDataChange] = []

    for key in sorted(set(before) | set(after)):
        b = before.get(key)
        a = after.get(key)
        if b is None and a is not None:
            fds = [
                FieldDiff(field=f, before=None, after=_redact(f, a.get(f)))
                for f in fields
                if a.get(f) is not None
            ]
            changes.append(
                MasterDataChange(entity=entity, key=key, change="created", fields=fds)
            )
            continue
        if a is None and b is not None:
            fds = [
                FieldDiff(field=f, before=_redact(f, b.get(f)), after=None)
                for f in fields
                if b.get(f) is not None
            ]
            changes.append(
                MasterDataChange(entity=entity, key=key, change="deleted", fields=fds)
            )
            continue
        assert b is not None and a is not None
        fds = []
        for f in fields:
            bv, av = b.get(f), a.get(f)
            if bv != av:
                fds.append(
                    FieldDiff(field=f, before=_redact(f, bv), after=_redact(f, av))
                )
        if fds:
            changes.append(
                MasterDataChange(entity=entity, key=key, change="updated", fields=fds)
            )
    return changes


def emit_master_data_changes(
    *,
    tenant_id: str,
    entity: str,
    before_rows: Sequence[Mapping[str, Any]],
    after_rows: Sequence[Mapping[str, Any]],
    sink: AuditSink | MemoryAuditSink | None = None,
    actor: str | None = "system",
    request_id: str | None = None,
) -> MasterDataAuditReport:
    """对比快照并写入 ``md.change`` 审计事件。"""
    if MD_CHANGE_EVENT not in AUDIT_EVENT_TYPES:
        raise RuntimeError("md.change missing from AUDIT_EVENT_TYPES")

    changes = diff_master_rows(entity, before_rows, after_rows)
    audit = sink or get_audit_sink()
    emitted = 0
    for ch in changes:
        detail = {
            "action": "md.change",
            "entity": ch.entity,
            "key": ch.key,
            "change": ch.change,
            "fields": [f.as_dict() for f in ch.fields],
        }
        event = AuditEvent(
            event_type=MD_CHANGE_EVENT,
            tenant_id=tenant_id,
            actor=actor,
            request_id=request_id,
            resource=f"{entity}:{ch.key}",
            detail=detail,
        )
        audit.emit(event)
        ch.audit_id = event.audit_id
        emitted += 1
    return MasterDataAuditReport(tenant_id=tenant_id, changes=changes, emitted=emitted)


def demo_master_snapshots(
    *, tenant_id: str = "demo-tenant"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """返回 (products_before, products_after, partners_before, partners_after)。"""
    products_before = [
        {
            "tenant_id": tenant_id,
            "sku_code": "SKU-1001",
            "name": "六角螺栓 M8",
            "uom": "pcs",
            "list_price_fen": 150,
            "unit_cost_fen": 80,
            "is_active": True,
        },
        {
            "tenant_id": tenant_id,
            "sku_code": "SKU-GONE",
            "name": "将删除",
            "list_price_fen": 10,
        },
    ]
    products_after = [
        {
            "tenant_id": tenant_id,
            "sku_code": "SKU-1001",
            "name": "六角螺栓 M8（改名）",
            "uom": "pcs",
            "list_price_fen": 180,
            "unit_cost_fen": 80,
            "is_active": True,
        },
        {
            "tenant_id": tenant_id,
            "sku_code": "SKU-NEW",
            "name": "新商品",
            "list_price_fen": 99,
            "unit_cost_fen": 50,
        },
    ]
    partners_before = [
        {
            "tenant_id": tenant_id,
            "partner_code": "C-001",
            "name": "枣阳某汽配",
            "partner_role": "customer",
            "phone_masked": "138****0001",
            "credit_limit_fen": 0,
        }
    ]
    partners_after = [
        {
            "tenant_id": tenant_id,
            "partner_code": "C-001",
            "name": "枣阳某汽配（更名）",
            "partner_role": "customer",
            "phone_masked": "138****0001",
            "credit_limit_fen": 500000,
        }
    ]
    return products_before, products_after, partners_before, partners_after


def report_to_json(report: MasterDataAuditReport) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2)


def report_to_markdown(report: MasterDataAuditReport) -> str:
    d = report.as_dict()
    lines = [
        f"# 主数据变更审计 · {d['tenant_id']}",
        "",
        f"- 变更条数：{d['change_count']}",
        f"- 已写入审计：{d['emitted']}",
        "",
    ]
    if report.changes:
        lines.extend(
            [
                "| 实体 | 键 | 动作 | 字段 |",
                "|------|----|------|------|",
            ]
        )
        for ch in report.changes:
            fields = ", ".join(
                f"{fd.field}:{fd.before!r}→{fd.after!r}" for fd in ch.fields
            )
            lines.append(f"| `{ch.entity}` | {ch.key} | {ch.change} | {fields} |")
        lines.append("")
    return "\n".join(lines)
