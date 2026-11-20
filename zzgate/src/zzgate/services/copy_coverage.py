"""全量复制同步覆盖率（必做包 AB）：单据类型 × 日期缺口。

对照 ``gjp-full-copy-sync`` 经营闭环单据类型清单，按业务日检查复制库是否有行；
输出覆盖率与缺口矩阵。旁路只读；无真实密钥；金额不参与本报告。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Mapping, Sequence

__all__ = [
    "REQUIRED_DOC_TYPES",
    "CopyCoverageCell",
    "CopyCoverageReport",
    "DocTypeCoverage",
    "build_copy_coverage",
    "default_demo_presence",
]

# 经营闭环优先单据类型（与全量复制同步地基对齐；实施时可按 Customer Zero 勾选）
REQUIRED_DOC_TYPES: tuple[str, ...] = (
    "md_product",
    "md_partner",
    "md_warehouse",
    "sale_out",
    "sale_return",
    "purchase_in",
    "purchase_return",
    "stock_move",
    "stock_transfer",
    "stocktake",
    "payment_in",
    "payment_out",
    "fulfillment",
    "production",
)


@dataclass
class CopyCoverageCell:
    doc_type: str
    biz_date: str
    present: bool
    row_count: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "doc_type": self.doc_type,
            "biz_date": self.biz_date,
            "present": self.present,
            "row_count": self.row_count,
            "gap": not self.present,
        }


@dataclass
class DocTypeCoverage:
    doc_type: str
    expected_days: int
    covered_days: int
    gap_dates: list[str] = field(default_factory=list)
    coverage_bps: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "doc_type": self.doc_type,
            "expected_days": self.expected_days,
            "covered_days": self.covered_days,
            "gap_count": len(self.gap_dates),
            "gap_dates": list(self.gap_dates),
            "coverage_bps": self.coverage_bps,
            "fully_covered": len(self.gap_dates) == 0 and self.expected_days > 0,
        }


@dataclass
class CopyCoverageReport:
    tenant_id: str
    window_start: str
    window_end: str
    doc_types: list[DocTypeCoverage] = field(default_factory=list)
    gaps: list[CopyCoverageCell] = field(default_factory=list)
    overall_coverage_bps: int = 0
    expected_cells: int = 0
    covered_cells: int = 0
    # 包 AE：可选挂载水位 + 失败可补跑（精髓 #1）
    watermark: dict[str, Any] | None = None
    resume: dict[str, Any] | None = None

    @property
    def gap_count(self) -> int:
        return len(self.gaps)

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "report": "copy_coverage",
            "tenant_id": self.tenant_id,
            "window_start": self.window_start,
            "window_end": self.window_end,
            "required_doc_types": list(REQUIRED_DOC_TYPES),
            "expected_cells": self.expected_cells,
            "covered_cells": self.covered_cells,
            "gap_count": self.gap_count,
            "overall_coverage_bps": self.overall_coverage_bps,
            "doc_types": [d.as_dict() for d in self.doc_types],
            "gaps": [g.as_dict() for g in self.gaps],
            "readonly": True,
            "note": "单据类型 × 业务日覆盖率；缺口=期望窗口内复制库无行",
        }
        if self.watermark is not None:
            out["watermark"] = dict(self.watermark)
            out["note"] = (
                "单据类型 × 业务日覆盖率 + 实体水位/失败可补跑（包 AE）"
            )
        if self.resume is not None:
            out["resume"] = dict(self.resume)
        return out


def _as_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _daterange(start: date, end: date) -> list[date]:
    if end < start:
        raise ValueError("window_end must be >= window_start")
    out: list[date] = []
    cur = start
    while cur <= end:
        out.append(cur)
        cur += timedelta(days=1)
    return out


def default_demo_presence(
    *,
    window_start: date,
    window_end: date,
) -> dict[str, dict[str, int]]:
    """演示覆盖：主数据全日有；销货/收款有；采购/生产等刻意留缺口。"""
    days = _daterange(window_start, window_end)
    presence: dict[str, dict[str, int]] = {}
    for dtype in ("md_product", "md_partner", "md_warehouse"):
        presence[dtype] = {d.isoformat(): 1 for d in days}
    # 销货：窗口内除最后一天
    sale_days = days[:-1] if len(days) > 1 else days
    presence["sale_out"] = {d.isoformat(): 2 for d in sale_days}
    presence["payment_in"] = {d.isoformat(): 1 for d in sale_days}
    # 销退仅首日
    if days:
        presence["sale_return"] = {days[0].isoformat(): 1}
    # 其余类型故意空 → 缺口可见
    return presence


def build_copy_coverage(
    *,
    tenant_id: str,
    window_start: date | str,
    window_end: date | str,
    presence: Mapping[str, Mapping[str, int]] | None = None,
    doc_types: Sequence[str] | None = None,
    copy_rows: Iterable[Mapping[str, Any]] | None = None,
    include_watermark: bool = False,
    watermark: Mapping[str, Any] | None = None,
    resume: Mapping[str, Any] | None = None,
) -> CopyCoverageReport:
    """Build doc_type × date coverage report from presence map or copy rows.

    ``presence``: ``{doc_type: {biz_date: row_count}}``
    ``copy_rows``: iterable of ``{doc_type, biz_date}`` (optional alternative).
    ``include_watermark``: 包 AE — 挂载水位与失败可补跑摘要。
    """
    start = _as_date(window_start)
    end = _as_date(window_end)
    days = _daterange(start, end)
    types = list(doc_types) if doc_types is not None else list(REQUIRED_DOC_TYPES)

    counts: dict[str, dict[str, int]] = {t: {} for t in types}
    if presence is not None:
        for dtype, by_day in presence.items():
            if dtype not in counts:
                counts[dtype] = {}
            for day, n in by_day.items():
                key = _as_date(day).isoformat()
                counts.setdefault(dtype, {})[key] = int(n)
    if copy_rows is not None:
        for row in copy_rows:
            dtype = str(row.get("doc_type") or "").strip()
            if not dtype:
                continue
            if dtype not in counts and doc_types is not None:
                continue
            biz = row.get("biz_date") or row.get("date")
            if biz is None or biz == "":
                continue
            key = _as_date(biz).isoformat()
            bucket = counts.setdefault(dtype, {})
            bucket[key] = int(bucket.get(key, 0)) + 1

    if presence is None and copy_rows is None:
        # 无输入时用演示覆盖，保证 CLI/API 可跑通
        demo = default_demo_presence(window_start=start, window_end=end)
        for dtype, by_day in demo.items():
            counts.setdefault(dtype, {}).update(
                {k: int(v) for k, v in by_day.items()}
            )

    type_rows: list[DocTypeCoverage] = []
    gaps: list[CopyCoverageCell] = []
    expected_cells = 0
    covered_cells = 0

    for dtype in types:
        gap_dates: list[str] = []
        covered = 0
        for d in days:
            iso = d.isoformat()
            n = int(counts.get(dtype, {}).get(iso, 0))
            expected_cells += 1
            if n > 0:
                covered += 1
                covered_cells += 1
            else:
                gap_dates.append(iso)
                gaps.append(
                    CopyCoverageCell(
                        doc_type=dtype,
                        biz_date=iso,
                        present=False,
                        row_count=0,
                    )
                )
        bps = int(round(covered * 10000 / len(days))) if days else 0
        type_rows.append(
            DocTypeCoverage(
                doc_type=dtype,
                expected_days=len(days),
                covered_days=covered,
                gap_dates=gap_dates,
                coverage_bps=bps,
            )
        )

    overall = (
        int(round(covered_cells * 10000 / expected_cells)) if expected_cells else 0
    )

    wm_payload: dict[str, Any] | None = dict(watermark) if watermark else None
    resume_payload: dict[str, Any] | None = dict(resume) if resume else None
    if include_watermark and wm_payload is None:
        from zzgate.services.sync_watermark import build_sync_watermark

        wm_report = build_sync_watermark(tenant_id=str(tenant_id))
        wm_payload = wm_report.as_dict()
        resume_payload = resume_payload or dict(wm_report.resume)

    return CopyCoverageReport(
        tenant_id=str(tenant_id),
        window_start=start.isoformat(),
        window_end=end.isoformat(),
        doc_types=type_rows,
        gaps=gaps,
        overall_coverage_bps=overall,
        expected_cells=expected_cells,
        covered_cells=covered_cells,
        watermark=wm_payload,
        resume=resume_payload,
    )
