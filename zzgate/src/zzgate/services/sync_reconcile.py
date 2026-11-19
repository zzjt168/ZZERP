"""同步对账报告（必做包 G）：按日对比源端单据数 vs UDM，输出差异清单。

旁路只读；不写源 ERP。可对 mock 适配器 / 内存 UDM 跑通。
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import TYPE_CHECKING, Any, Iterable

from zzgate.repo.udm_store import MemoryUdmStore, UdmStore, _as_date

if TYPE_CHECKING:
    from zzgate.adapters.base import BaseAdapter

__all__ = [
    "DayCount",
    "ReconcileDiff",
    "SyncReconcileReport",
    "build_sync_reconcile_report",
    "report_to_json",
    "report_to_markdown",
]


@dataclass
class DayCount:
    biz_date: str
    source_count: int
    udm_count: int

    @property
    def delta(self) -> int:
        return self.source_count - self.udm_count

    def as_dict(self) -> dict[str, Any]:
        return {
            "biz_date": self.biz_date,
            "source_count": self.source_count,
            "udm_count": self.udm_count,
            "delta": self.delta,
            "matched": self.source_count == self.udm_count,
        }


@dataclass
class ReconcileDiff:
    kind: str  # missing_in_udm | extra_in_udm | count_mismatch
    biz_date: str
    doc_no: str | None = None
    source_count: int | None = None
    udm_count: int | None = None
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "biz_date": self.biz_date,
            "doc_no": self.doc_no,
            "source_count": self.source_count,
            "udm_count": self.udm_count,
            "detail": self.detail,
        }


@dataclass
class SyncReconcileReport:
    tenant_id: str
    entity: str
    days: list[DayCount] = field(default_factory=list)
    diffs: list[ReconcileDiff] = field(default_factory=list)
    source_total: int = 0
    udm_total: int = 0
    matched: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "sync_reconcile",
            "tenant_id": self.tenant_id,
            "entity": self.entity,
            "source_total": self.source_total,
            "udm_total": self.udm_total,
            "matched": self.matched,
            "day_counts": [d.as_dict() for d in self.days],
            "diffs": [d.as_dict() for d in self.diffs],
            "diff_count": len(self.diffs),
        }


def _normalize_biz_date(value: Any) -> str | None:
    if value is None or value == "":
        return None
    try:
        return _as_date(value).isoformat()
    except (TypeError, ValueError):
        text = str(value).strip().replace("/", "-")
        if len(text) >= 8 and text[:8].isdigit() and "-" not in text[:8]:
            # YYYYMMDD
            return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
        try:
            return date.fromisoformat(text[:10]).isoformat()
        except ValueError:
            return None


def _source_doc_keys(
    adapter: BaseAdapter,
    *,
    since: datetime | None = None,
) -> tuple[Counter[str], dict[str, set[str]], list[dict[str, Any]]]:
    """Return per-day counts, per-day doc_no sets, and raw mapped rows (good only)."""
    raw = list(adapter.fetch_docs(since=since))
    mapped = list(adapter.map_to_udm("doc_header", raw))
    day_counts: Counter[str] = Counter()
    day_docs: dict[str, set[str]] = defaultdict(set)
    good: list[dict[str, Any]] = []
    for row in mapped:
        if "_reject" in row:
            continue
        biz = _normalize_biz_date(row.get("biz_date"))
        doc_no = str(row.get("doc_no") or "").strip()
        if not biz or not doc_no:
            continue
        day_counts[biz] += 1
        day_docs[biz].add(doc_no)
        good.append({**row, "biz_date": biz, "doc_no": doc_no})
    return day_counts, day_docs, good


def _udm_doc_keys(
    store: MemoryUdmStore | UdmStore,
    tenant_id: str,
) -> tuple[Counter[str], dict[str, set[str]]]:
    day_counts: Counter[str] = Counter()
    day_docs: dict[str, set[str]] = defaultdict(set)
    rows: Iterable[dict[str, Any]]
    if isinstance(store, MemoryUdmStore):
        rows = [v for (tid, _no, _biz), v in store.docs.items() if tid == tenant_id]
    elif hasattr(store, "list_docs"):
        rows = store.list_docs(tenant_id)  # type: ignore[attr-defined]
    else:
        raise TypeError("store must be MemoryUdmStore or expose list_docs(tenant_id)")
    for row in rows:
        biz = _normalize_biz_date(row.get("biz_date"))
        doc_no = str(row.get("doc_no") or "").strip()
        if not biz or not doc_no:
            continue
        day_counts[biz] += 1
        day_docs[biz].add(doc_no)
    return day_counts, day_docs


def build_sync_reconcile_report(
    *,
    tenant_id: str,
    adapter: BaseAdapter,
    store: MemoryUdmStore | UdmStore,
    since: datetime | None = None,
    entity: str = "doc_header",
) -> SyncReconcileReport:
    """按日对账：源端（适配器映射后）vs UDM。"""
    if entity != "doc_header":
        raise ValueError("sync reconcile currently supports entity=doc_header only")

    src_counts, src_docs, _ = _source_doc_keys(adapter, since=since)
    udm_counts, udm_docs = _udm_doc_keys(store, tenant_id)

    all_days = sorted(set(src_counts) | set(udm_counts))
    days: list[DayCount] = []
    diffs: list[ReconcileDiff] = []

    for day in all_days:
        sc = int(src_counts.get(day, 0))
        uc = int(udm_counts.get(day, 0))
        days.append(DayCount(biz_date=day, source_count=sc, udm_count=uc))
        if sc != uc:
            diffs.append(
                ReconcileDiff(
                    kind="count_mismatch",
                    biz_date=day,
                    source_count=sc,
                    udm_count=uc,
                    detail=f"source={sc} udm={uc} delta={sc - uc}",
                )
            )
        missing = sorted(src_docs.get(day, set()) - udm_docs.get(day, set()))
        for doc_no in missing:
            diffs.append(
                ReconcileDiff(
                    kind="missing_in_udm",
                    biz_date=day,
                    doc_no=doc_no,
                    detail="present in source, absent in UDM",
                )
            )
        extra = sorted(udm_docs.get(day, set()) - src_docs.get(day, set()))
        for doc_no in extra:
            diffs.append(
                ReconcileDiff(
                    kind="extra_in_udm",
                    biz_date=day,
                    doc_no=doc_no,
                    detail="present in UDM, absent in source",
                )
            )

    source_total = sum(src_counts.values())
    udm_total = sum(udm_counts.values())
    matched = len(diffs) == 0 and source_total == udm_total
    return SyncReconcileReport(
        tenant_id=tenant_id,
        entity=entity,
        days=days,
        diffs=diffs,
        source_total=source_total,
        udm_total=udm_total,
        matched=matched,
    )


def report_to_json(report: SyncReconcileReport) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2)


def report_to_markdown(report: SyncReconcileReport) -> str:
    d = report.as_dict()
    lines = [
        f"# 同步对账报告 · {d['tenant_id']}",
        "",
        f"- 实体：`{d['entity']}`",
        f"- 源端合计：{d['source_total']}",
        f"- UDM 合计：{d['udm_total']}",
        f"- 对齐：{'是' if d['matched'] else '否'}",
        f"- 差异条数：{d['diff_count']}",
        "",
        "| 业务日 | 源端 | UDM | Δ | 对齐 |",
        "|--------|------|-----|---|------|",
    ]
    for day in report.days:
        ok = "✓" if day.source_count == day.udm_count else "✗"
        lines.append(
            f"| {day.biz_date} | {day.source_count} | {day.udm_count} | {day.delta} | {ok} |"
        )
    if report.diffs:
        lines.extend(["", "## 差异清单", "", "| 类型 | 业务日 | 单号 | 说明 |", "|------|--------|------|------|"])
        for diff in report.diffs:
            lines.append(
                f"| `{diff.kind}` | {diff.biz_date} | {diff.doc_no or '—'} | {diff.detail} |"
            )
    lines.append("")
    return "\n".join(lines)
