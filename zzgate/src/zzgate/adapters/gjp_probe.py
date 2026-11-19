"""GjpProbe — 管家婆表结构探测（样例 / mock，不连真实客户库）。

输出：表名、行数、字段列表报告。真实 SQL Server 探测属后续现场 Sprint。
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ColumnInfo:
    name: str
    data_type: str
    nullable: bool = True


@dataclass
class TableReport:
    table_name: str
    row_count: int
    columns: list[ColumnInfo] = field(default_factory=list)


@dataclass
class ProbeReport:
    source: str
    adapter_hint: str
    tables: list[TableReport] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "adapter_hint": self.adapter_hint,
            "tables": [
                {
                    "table_name": t.table_name,
                    "row_count": t.row_count,
                    "columns": [asdict(c) for c in t.columns],
                }
                for t in self.tables
            ],
        }

    def to_text(self) -> str:
        lines = [
            f"GjpProbe report · source={self.source} · hint={self.adapter_hint}",
            f"tables: {len(self.tables)}",
            "",
        ]
        for t in self.tables:
            lines.append(f"## {t.table_name}  (rows={t.row_count})")
            for c in t.columns:
                null = "NULL" if c.nullable else "NOT NULL"
                lines.append(f"  - {c.name}: {c.data_type} {null}")
            lines.append("")
        return "\n".join(lines)


class GjpProbe:
    """Probe mock/sample schema JSON or in-memory catalog."""

    def __init__(self, catalog: dict[str, Any] | None = None) -> None:
        self.catalog = catalog or {}

    @classmethod
    def from_json_file(cls, path: Path | str) -> GjpProbe:
        p = Path(path)
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("mock schema root must be an object")
        return cls(catalog=data)

    def probe(self) -> ProbeReport:
        meta = self.catalog.get("_meta") or {}
        tables_raw = self.catalog.get("tables") or {}
        reports: list[TableReport] = []
        if isinstance(tables_raw, list):
            # list of {name, row_count, columns}
            for item in tables_raw:
                reports.append(self._table_from_item(item))
        elif isinstance(tables_raw, dict):
            for name, item in tables_raw.items():
                if isinstance(item, dict):
                    payload = {"name": name, **item}
                else:
                    payload = {"name": name, "row_count": 0, "columns": []}
                reports.append(self._table_from_item(payload))
        else:
            raise ValueError("catalog.tables must be list or mapping")

        reports.sort(key=lambda t: t.table_name)
        return ProbeReport(
            source=str(meta.get("source") or "mock"),
            adapter_hint=str(meta.get("adapter_hint") or "gjp"),
            tables=reports,
        )

    @staticmethod
    def _table_from_item(item: dict[str, Any]) -> TableReport:
        name = str(item.get("name") or item.get("table_name") or "")
        if not name:
            raise ValueError("table entry missing name")
        cols_raw = item.get("columns") or []
        columns: list[ColumnInfo] = []
        for col in cols_raw:
            if isinstance(col, str):
                columns.append(ColumnInfo(name=col, data_type="unknown"))
            elif isinstance(col, dict):
                columns.append(
                    ColumnInfo(
                        name=str(col.get("name")),
                        data_type=str(col.get("data_type") or col.get("type") or "unknown"),
                        nullable=bool(col.get("nullable", True)),
                    )
                )
            else:
                raise ValueError(f"invalid column entry in {name}: {col!r}")
        return TableReport(
            table_name=name,
            row_count=int(item.get("row_count") or item.get("rows") or 0),
            columns=columns,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ZZGate GjpProbe (mock/sample schema)")
    parser.add_argument(
        "--mock",
        type=Path,
        required=True,
        help="path to mock schema JSON (see examples/gjp_mock_schema.json)",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
    )
    args = parser.parse_args(argv)
    report = GjpProbe.from_json_file(args.mock).probe()
    if args.format == "json":
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(report.to_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
