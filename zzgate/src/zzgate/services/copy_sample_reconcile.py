"""复制库与源端抽样对拍一键报告（必做包 AB）：金额 / 单号。

与包 P ``sync_sample_compare``（多字段）区分：本报告只对拍 ``doc_no`` 与
``total_amount_fen``（金额分），一键输出匹配/差额/缺失。旁路只读；无真实密钥。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Mapping, Sequence

__all__ = [
    "COMPARE_KEYS",
    "CopySampleItem",
    "CopySampleReconcileReport",
    "AmountDiff",
    "build_copy_sample_reconcile",
    "default_demo_pairs",
    "report_to_markdown",
]

COMPARE_KEYS: tuple[str, ...] = ("doc_no", "total_amount_fen")


@dataclass
class AmountDiff:
    field: str
    source: Any
    copy: Any

    def as_dict(self) -> dict[str, Any]:
        return {"field": self.field, "source": self.source, "copy": self.copy}


@dataclass
class CopySampleItem:
    doc_no: str
    biz_date: str
    matched: bool
    missing_in_copy: bool = False
    source_amount_fen: int | None = None
    copy_amount_fen: int | None = None
    amount_gap_fen: int | None = None
    diffs: list[AmountDiff] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "doc_no": self.doc_no,
            "biz_date": self.biz_date,
            "matched": self.matched,
            "missing_in_copy": self.missing_in_copy,
            "source_amount_fen": self.source_amount_fen,
            "copy_amount_fen": self.copy_amount_fen,
            "amount_gap_fen": self.amount_gap_fen,
            "diffs": [d.as_dict() for d in self.diffs],
        }


@dataclass
class CopySampleReconcileReport:
    tenant_id: str
    sample_size: int
    population: int
    seed: int
    matched_count: int = 0
    mismatch_count: int = 0
    missing_count: int = 0
    samples: list[CopySampleItem] = field(default_factory=list)

    @property
    def all_matched(self) -> bool:
        return self.mismatch_count == 0 and self.missing_count == 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "copy_sample_reconcile",
            "tenant_id": self.tenant_id,
            "sample_size": self.sample_size,
            "population": self.population,
            "seed": self.seed,
            "compare_keys": list(COMPARE_KEYS),
            "amounts_unit": "fen",
            "matched_count": self.matched_count,
            "mismatch_count": self.mismatch_count,
            "missing_count": self.missing_count,
            "all_matched": self.all_matched,
            "samples": [s.as_dict() for s in self.samples],
            "readonly": True,
            "note": "一键对拍：单号 + 金额（分）；旁路只读，不写源 ERP",
        }


def _biz_date_str(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip().replace("/", "-")
    if len(text) >= 8 and text[:8].isdigit() and "-" not in text[:8]:
        return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
    try:
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        return text[:10]


def _doc_key(row: Mapping[str, Any]) -> tuple[str, str] | None:
    doc_no = row.get("doc_no") or row.get("number")
    if doc_no is None or doc_no == "":
        return None
    biz = row.get("biz_date") or row.get("date")
    if biz is None or biz == "":
        return None
    return str(doc_no), _biz_date_str(biz)


def _amount_fen(row: Mapping[str, Any]) -> int:
    if "total_amount_fen" in row and row["total_amount_fen"] is not None:
        return int(row["total_amount_fen"])
    if "amount_fen" in row and row["amount_fen"] is not None:
        return int(row["amount_fen"])
    # 源端有时以元浮点给出（演示）；转分
    if "total" in row and row["total"] is not None:
        return int(round(float(row["total"]) * 100))
    return 0


def default_demo_pairs() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """演示源端 / 复制库对：多数匹配，含一笔金额差与一笔缺失。"""
    source = [
        {
            "doc_no": "XS-20261101-001",
            "biz_date": "2026-11-01",
            "total_amount_fen": 15000,
        },
        {
            "doc_no": "XS-20261102-001",
            "biz_date": "2026-11-02",
            "total_amount_fen": 8850,
        },
        {
            "doc_no": "XS-20261103-001",
            "biz_date": "2026-11-03",
            "total_amount_fen": 2000,
        },
        {
            "doc_no": "XS-20261104-001",
            "biz_date": "2026-11-04",
            "total_amount_fen": 1000,
        },
    ]
    copy = [
        {
            "doc_no": "XS-20261101-001",
            "biz_date": "2026-11-01",
            "total_amount_fen": 15000,
        },
        {
            "doc_no": "XS-20261102-001",
            "biz_date": "2026-11-02",
            "total_amount_fen": 8800,  # 差额 50 分
        },
        {
            "doc_no": "XS-20261103-001",
            "biz_date": "2026-11-03",
            "total_amount_fen": 2000,
        },
        # XS-20261104-001 故意缺失
    ]
    return source, copy


def build_copy_sample_reconcile(
    *,
    tenant_id: str,
    source_rows: Sequence[Mapping[str, Any]] | None = None,
    copy_rows: Sequence[Mapping[str, Any]] | None = None,
    sample_size: int = 5,
    seed: int = 42,
) -> CopySampleReconcileReport:
    """Sample source docs and reconcile doc_no + amount_fen against copy."""
    if sample_size < 1:
        raise ValueError("sample_size must be >= 1")

    if source_rows is None and copy_rows is None:
        source_rows, copy_rows = default_demo_pairs()
    src_list = list(source_rows or [])
    cpy_list = list(copy_rows or [])

    population: list[dict[str, Any]] = []
    for row in src_list:
        key = _doc_key(row)
        if key is None:
            continue
        population.append(dict(row))

    copy_index: dict[tuple[str, str], dict[str, Any]] = {}
    for row in cpy_list:
        key = _doc_key(row)
        if key is not None:
            copy_index[key] = dict(row)

    n = min(sample_size, len(population))
    rng = random.Random(seed)
    picked = rng.sample(population, n) if n else []

    samples: list[CopySampleItem] = []
    matched = 0
    mismatch = 0
    missing = 0

    for src in picked:
        key = _doc_key(src)
        assert key is not None
        doc_no, biz = key
        src_amt = _amount_fen(src)
        cpy = copy_index.get(key)
        if cpy is None:
            missing += 1
            samples.append(
                CopySampleItem(
                    doc_no=doc_no,
                    biz_date=biz,
                    matched=False,
                    missing_in_copy=True,
                    source_amount_fen=src_amt,
                    copy_amount_fen=None,
                    amount_gap_fen=None,
                    diffs=[
                        AmountDiff(field="doc_no", source=doc_no, copy=None),
                    ],
                )
            )
            continue

        cpy_amt = _amount_fen(cpy)
        diffs: list[AmountDiff] = []
        # 单号已作为键匹配；再核对金额
        if src_amt != cpy_amt:
            diffs.append(
                AmountDiff(field="total_amount_fen", source=src_amt, copy=cpy_amt)
            )
        ok = not diffs
        if ok:
            matched += 1
        else:
            mismatch += 1
        samples.append(
            CopySampleItem(
                doc_no=doc_no,
                biz_date=biz,
                matched=ok,
                missing_in_copy=False,
                source_amount_fen=src_amt,
                copy_amount_fen=cpy_amt,
                amount_gap_fen=src_amt - cpy_amt,
                diffs=diffs,
            )
        )

    return CopySampleReconcileReport(
        tenant_id=str(tenant_id),
        sample_size=n,
        population=len(population),
        seed=seed,
        matched_count=matched,
        mismatch_count=mismatch,
        missing_count=missing,
        samples=samples,
    )


def report_to_markdown(report: CopySampleReconcileReport) -> str:
    lines = [
        f"# 复制库抽样对拍 · tenant `{report.tenant_id}`",
        "",
        f"- 抽样: **{report.sample_size}** / 总体 {report.population}（seed={report.seed}）",
        f"- 匹配: {report.matched_count} · 金额不一致: {report.mismatch_count} · 复制缺失: {report.missing_count}",
        f"- 全部通过: {'是' if report.all_matched else '否'}",
        f"- 对比键: {', '.join(COMPARE_KEYS)}（金额单位：分）",
        "",
        "| doc_no | biz_date | 源端分 | 复制分 | 差额分 | 结果 |",
        "|--------|----------|--------|--------|--------|------|",
    ]
    for s in report.samples:
        if s.missing_in_copy:
            result = "missing_in_copy"
        elif s.matched:
            result = "ok"
        else:
            result = "amount_mismatch"
        lines.append(
            f"| {s.doc_no} | {s.biz_date} | {s.source_amount_fen} | "
            f"{s.copy_amount_fen if s.copy_amount_fen is not None else '—'} | "
            f"{s.amount_gap_fen if s.amount_gap_fen is not None else '—'} | {result} |"
        )
    lines.append("")
    return "\n".join(lines)
