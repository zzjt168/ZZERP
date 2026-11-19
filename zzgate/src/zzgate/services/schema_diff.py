"""字段口径变更 diff（包 L）：对比两版 meta/schema。

输入为 ``build_metric_schema()`` 形状的字典；输出 metrics / fields / endpoints 变更。
旁路只读；无真实密钥。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from zzgate.services.metric_schema import build_metric_schema


@dataclass
class DiffItem:
    kind: str  # metric | field | endpoint
    change: str  # added | removed | changed
    key: str
    before: Any = None
    after: Any = None
    changed_keys: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "change": self.change,
            "key": self.key,
            "before": self.before,
            "after": self.after,
            "changed_keys": list(self.changed_keys),
        }


@dataclass
class SchemaDiffReport:
    left_version: str | None
    right_version: str | None
    left_format: str | None
    right_format: str | None
    added: int
    removed: int
    changed: int
    items: list[DiffItem]
    identical: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "left_version": self.left_version,
            "right_version": self.right_version,
            "left_format": self.left_format,
            "right_format": self.right_format,
            "added": self.added,
            "removed": self.removed,
            "changed": self.changed,
            "identical": self.identical,
            "items": [i.as_dict() for i in self.items],
        }

    def to_markdown(self) -> str:
        lines = [
            "# ZZGate meta/schema 口径 diff",
            "",
            f"- left: `{self.left_version}` ({self.left_format})",
            f"- right: `{self.right_version}` ({self.right_format})",
            f"- added/removed/changed: **{self.added}** / **{self.removed}** / **{self.changed}**",
            f"- identical: {self.identical}",
            "",
        ]
        if not self.items:
            lines.append("_两版口径完全一致。_")
            lines.append("")
            return "\n".join(lines)
        lines.append("| kind | change | key | detail |")
        lines.append("|------|--------|-----|--------|")
        for it in self.items:
            detail = ",".join(it.changed_keys) if it.changed_keys else ""
            lines.append(f"| {it.kind} | {it.change} | `{it.key}` | {detail} |")
        lines.append("")
        return "\n".join(lines)


def _index_by(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        k = row.get(key)
        if k is None:
            continue
        out[str(k)] = dict(row)
    return out


def _endpoint_key(row: dict[str, Any]) -> str:
    method = str(row.get("method") or "GET").upper()
    path = str(row.get("path") or "")
    return f"{method} {path}"


def _changed_keys(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    keys = sorted(set(a) | set(b))
    return [k for k in keys if a.get(k) != b.get(k)]


def diff_metric_schemas(
    left: dict[str, Any],
    right: dict[str, Any],
) -> SchemaDiffReport:
    """对比两版 schema；right 通常为当前 ``build_metric_schema()``。"""
    items: list[DiffItem] = []

    left_metrics = _index_by(list(left.get("metrics") or []), "metric_id")
    right_metrics = _index_by(list(right.get("metrics") or []), "metric_id")
    for mid in sorted(set(left_metrics) | set(right_metrics)):
        if mid not in left_metrics:
            items.append(
                DiffItem(kind="metric", change="added", key=mid, after=right_metrics[mid])
            )
        elif mid not in right_metrics:
            items.append(
                DiffItem(kind="metric", change="removed", key=mid, before=left_metrics[mid])
            )
        else:
            ck = _changed_keys(left_metrics[mid], right_metrics[mid])
            if ck:
                items.append(
                    DiffItem(
                        kind="metric",
                        change="changed",
                        key=mid,
                        before=left_metrics[mid],
                        after=right_metrics[mid],
                        changed_keys=ck,
                    )
                )

    left_fields = _index_by(list(left.get("fields") or []), "field")
    right_fields = _index_by(list(right.get("fields") or []), "field")
    for fid in sorted(set(left_fields) | set(right_fields)):
        if fid not in left_fields:
            items.append(
                DiffItem(kind="field", change="added", key=fid, after=right_fields[fid])
            )
        elif fid not in right_fields:
            items.append(
                DiffItem(kind="field", change="removed", key=fid, before=left_fields[fid])
            )
        else:
            ck = _changed_keys(left_fields[fid], right_fields[fid])
            if ck:
                items.append(
                    DiffItem(
                        kind="field",
                        change="changed",
                        key=fid,
                        before=left_fields[fid],
                        after=right_fields[fid],
                        changed_keys=ck,
                    )
                )

    left_eps = {
        _endpoint_key(e): e for e in (left.get("endpoints") or []) if isinstance(e, dict)
    }
    right_eps = {
        _endpoint_key(e): e for e in (right.get("endpoints") or []) if isinstance(e, dict)
    }
    for ek in sorted(set(left_eps) | set(right_eps)):
        if ek not in left_eps:
            items.append(
                DiffItem(kind="endpoint", change="added", key=ek, after=right_eps[ek])
            )
        elif ek not in right_eps:
            items.append(
                DiffItem(kind="endpoint", change="removed", key=ek, before=left_eps[ek])
            )
        else:
            ck = _changed_keys(left_eps[ek], right_eps[ek])
            if ck:
                items.append(
                    DiffItem(
                        kind="endpoint",
                        change="changed",
                        key=ek,
                        before=left_eps[ek],
                        after=right_eps[ek],
                        changed_keys=ck,
                    )
                )

    added = sum(1 for i in items if i.change == "added")
    removed = sum(1 for i in items if i.change == "removed")
    changed = sum(1 for i in items if i.change == "changed")
    return SchemaDiffReport(
        left_version=left.get("metric_schema_version"),
        right_version=right.get("metric_schema_version"),
        left_format=left.get("schema_format"),
        right_format=right.get("schema_format"),
        added=added,
        removed=removed,
        changed=changed,
        items=items,
        identical=not items,
    )


def load_schema_snapshot(path: str | Path) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("schema snapshot must be a JSON object")
    return data


def diff_against_current(
    left: dict[str, Any] | None = None,
    *,
    left_path: str | Path | None = None,
) -> SchemaDiffReport:
    if left is None and left_path is None:
        raise ValueError("provide left schema dict or left_path")
    if left is None:
        left = load_schema_snapshot(left_path)  # type: ignore[arg-type]
    return diff_metric_schemas(left, build_metric_schema())


def report_to_json(report: SchemaDiffReport) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2)


def report_to_markdown(report: SchemaDiffReport) -> str:
    text = report.to_markdown()
    return text if text.endswith("\n") else text + "\n"


__all__ = [
    "DiffItem",
    "SchemaDiffReport",
    "diff_metric_schemas",
    "diff_against_current",
    "load_schema_snapshot",
    "report_to_json",
    "report_to_markdown",
]
