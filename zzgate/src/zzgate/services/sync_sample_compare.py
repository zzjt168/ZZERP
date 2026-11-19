"""源端采样对拍（必做包 P）：随机 N 单字段级对比。

从源端适配器抽样单据，与 UDM 同键行逐字段比对；旁路只读；无真实密钥。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Sequence

from zzgate.adapters.base import BaseAdapter
from zzgate.repo.udm_store import MemoryUdmStore, UdmStore, _as_date

__all__ = [
    "COMPARE_FIELDS",
    "FieldDiff",
    "SampleDocCompare",
    "SyncSampleCompareReport",
    "build_sync_sample_compare",
    "report_to_json",
    "report_to_markdown",
]

# 对拍核心字段（金额分 / 类型 / 状态 / 来源）
COMPARE_FIELDS: tuple[str, ...] = (
    "doc_type",
    "total_amount_fen",
    "tax_amount_fen",
    "status",
    "partner_id",
    "source_ref",
)


@dataclass
class FieldDiff:
    field: str
    source: Any
    udm: Any

    def as_dict(self) -> dict[str, Any]:
        return {"field": self.field, "source": self.source, "udm": self.udm}


@dataclass
class SampleDocCompare:
    doc_no: str
    biz_date: str
    matched: bool
    missing_in_udm: bool = False
    diffs: list[FieldDiff] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "doc_no": self.doc_no,
            "biz_date": self.biz_date,
            "matched": self.matched,
            "missing_in_udm": self.missing_in_udm,
            "diffs": [d.as_dict() for d in self.diffs],
        }


@dataclass
class SyncSampleCompareReport:
    tenant_id: str
    sample_size: int
    population: int
    seed: int
    fields: list[str] = field(default_factory=list)
    samples: list[SampleDocCompare] = field(default_factory=list)
    matched_count: int = 0
    mismatch_count: int = 0
    missing_count: int = 0

    @property
    def all_matched(self) -> bool:
        return self.mismatch_count == 0 and self.missing_count == 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "sync_sample_compare",
            "tenant_id": self.tenant_id,
            "sample_size": self.sample_size,
            "population": self.population,
            "seed": self.seed,
            "fields": list(self.fields),
            "matched_count": self.matched_count,
            "mismatch_count": self.mismatch_count,
            "missing_count": self.missing_count,
            "all_matched": self.all_matched,
            "samples": [s.as_dict() for s in self.samples],
        }


def _biz_date_str(value: Any) -> str:
    try:
        return _as_date(value).isoformat()
    except (TypeError, ValueError):
        text = str(value or "").strip().replace("/", "-")
        if len(text) >= 8 and text[:8].isdigit() and "-" not in text[:8]:
            return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
        try:
            return date.fromisoformat(text[:10]).isoformat()
        except ValueError:
            return text[:10]


def _doc_key(row: dict[str, Any]) -> tuple[str, str] | None:
    doc_no = row.get("doc_no")
    if doc_no is None or doc_no == "":
        return None
    biz = row.get("biz_date") or row.get("date")
    if biz is None or biz == "":
        return None
    return str(doc_no), _biz_date_str(biz)


def _normalize_field(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.replace(tzinfo=None).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


def _source_good_docs(adapter: BaseAdapter) -> list[dict[str, Any]]:
    raw = list(adapter.fetch_docs(since=None))
    mapped = list(adapter.map_to_udm("doc_header", raw))
    good: list[dict[str, Any]] = []
    for row in mapped:
        if "_reject" in row:
            continue
        clean = {k: v for k, v in row.items() if not str(k).startswith("_")}
        if row.get("_source_ref"):
            clean.setdefault("source_ref", row["_source_ref"])
        if _doc_key(clean) is None:
            continue
        good.append(clean)
    return good


def _udm_index(store: UdmStore, tenant_id: str) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    if isinstance(store, MemoryUdmStore):
        for row in store.list_docs(tenant_id, include_deleted=False):
            key = _doc_key(row)
            if key is not None:
                out[key] = row
        return out
    # Protocol 兜底：无 list_docs 时跳过
    list_fn = getattr(store, "list_docs", None)
    if callable(list_fn):
        for row in list_fn(tenant_id):
            key = _doc_key(row)
            if key is not None:
                out[key] = row
    return out


def build_sync_sample_compare(
    *,
    tenant_id: str,
    adapter: BaseAdapter,
    store: UdmStore,
    sample_size: int = 5,
    seed: int = 42,
    fields: Sequence[str] | None = None,
) -> SyncSampleCompareReport:
    """随机抽 N 张源端单据，与 UDM 做字段级对拍。"""
    if sample_size < 1:
        raise ValueError("sample_size must be >= 1")
    compare_fields = list(fields or COMPARE_FIELDS)
    population = _source_good_docs(adapter)
    n = min(sample_size, len(population))
    rng = random.Random(seed)
    picked = rng.sample(population, n) if n else []

    udm = _udm_index(store, tenant_id)
    samples: list[SampleDocCompare] = []
    matched = 0
    mismatch = 0
    missing = 0

    for src in picked:
        key = _doc_key(src)
        assert key is not None
        doc_no, biz = key
        udm_row = udm.get(key)
        if udm_row is None:
            missing += 1
            samples.append(
                SampleDocCompare(
                    doc_no=doc_no,
                    biz_date=biz,
                    matched=False,
                    missing_in_udm=True,
                )
            )
            continue
        diffs: list[FieldDiff] = []
        for fname in compare_fields:
            sv = _normalize_field(src.get(fname))
            uv = _normalize_field(udm_row.get(fname))
            if sv != uv:
                diffs.append(FieldDiff(field=fname, source=sv, udm=uv))
        ok = not diffs
        if ok:
            matched += 1
        else:
            mismatch += 1
        samples.append(
            SampleDocCompare(
                doc_no=doc_no,
                biz_date=biz,
                matched=ok,
                missing_in_udm=False,
                diffs=diffs,
            )
        )

    return SyncSampleCompareReport(
        tenant_id=tenant_id,
        sample_size=n,
        population=len(population),
        seed=seed,
        fields=compare_fields,
        samples=samples,
        matched_count=matched,
        mismatch_count=mismatch,
        missing_count=missing,
    )


def report_to_json(report: SyncSampleCompareReport) -> str:
    import json

    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2)


def report_to_markdown(report: SyncSampleCompareReport) -> str:
    lines = [
        f"# 源端采样对拍 · tenant `{report.tenant_id}`",
        "",
        f"- 抽样: **{report.sample_size}** / 总体 {report.population}（seed={report.seed}）",
        f"- 匹配: {report.matched_count} · 字段不一致: {report.mismatch_count} · UDM 缺失: {report.missing_count}",
        f"- 全部通过: {'是' if report.all_matched else '否'}",
        f"- 对比字段: {', '.join(report.fields)}",
        "",
        "| doc_no | biz_date | 结果 | 差异 |",
        "|--------|----------|------|------|",
    ]
    for s in report.samples:
        if s.missing_in_udm:
            result = "missing_in_udm"
            detail = "—"
        elif s.matched:
            result = "ok"
            detail = "—"
        else:
            result = "mismatch"
            detail = "; ".join(
                f"{d.field}: src={d.source!r} udm={d.udm!r}" for d in s.diffs
            )
        lines.append(f"| {s.doc_no} | {s.biz_date} | {result} | {detail} |")
    lines.append("")
    return "\n".join(lines)
