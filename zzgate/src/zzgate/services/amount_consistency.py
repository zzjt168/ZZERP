"""金额分位一致性校验（必做包 N / 第 4 项）。

规范：存储一律整分；展示层按元。本模块旁路只读扫描 UDM 快照，
核对 (1) fen ↔ 展示元 round-trip；(2) 单据头合计 vs 行金额合计；
(3) 非整分 / float 残留。输出异常单号清单。无真实密钥、不写源 ERP。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Mapping, Sequence

from zzgate.services.cleanse import yuan_to_fen

__all__ = [
    "AmountAnomaly",
    "AmountConsistencyReport",
    "build_amount_consistency_report",
    "demo_amount_fixture",
    "report_to_json",
    "report_to_markdown",
]

# header 上可能出现的「展示元」字段名
_YUAN_ALIASES = (
    "total_amount_yuan",
    "amount_yuan",
    "display_yuan",
    "total_yuan",
    "amount_display_yuan",
)

_FEN_HEADER_FIELDS = ("total_amount_fen", "tax_amount_fen")
_FEN_LINE_FIELDS = ("amount_fen", "unit_price_fen", "cost_fen")


@dataclass
class AmountAnomaly:
    kind: str
    doc_no: str
    biz_date: str | None = None
    fen: int | None = None
    yuan: Any = None
    expected_fen: int | None = None
    line_sum_fen: int | None = None
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "doc_no": self.doc_no,
            "biz_date": self.biz_date,
            "fen": self.fen,
            "yuan": self.yuan,
            "expected_fen": self.expected_fen,
            "line_sum_fen": self.line_sum_fen,
            "detail": self.detail,
        }


@dataclass
class AmountConsistencyReport:
    tenant_id: str
    checked_headers: int = 0
    checked_lines: int = 0
    anomalies: list[AmountAnomaly] = field(default_factory=list)
    abnormal_doc_nos: list[str] = field(default_factory=list)
    ok: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "amount_consistency",
            "tenant_id": self.tenant_id,
            "checked_headers": self.checked_headers,
            "checked_lines": self.checked_lines,
            "anomaly_count": len(self.anomalies),
            "abnormal_doc_nos": list(self.abnormal_doc_nos),
            "ok": self.ok,
            "anomalies": [a.as_dict() for a in self.anomalies],
        }


def _as_int_fen(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, float):
        # float 残留：若已是整值仍可读，但调用方应另记 float_residue
        try:
            return int(Decimal(str(value)).to_integral_value(rounding=ROUND_HALF_UP))
        except (InvalidOperation, ValueError):
            return None
    try:
        return int(Decimal(str(value)).to_integral_value(rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _pick_yuan(row: Mapping[str, Any]) -> Any:
    for key in _YUAN_ALIASES:
        if key in row and row.get(key) is not None and row.get(key) != "":
            return row.get(key)
    # meta 内嵌展示元
    meta = row.get("meta")
    if isinstance(meta, Mapping):
        for key in _YUAN_ALIASES:
            if key in meta and meta.get(key) is not None and meta.get(key) != "":
                return meta.get(key)
    return None


def _doc_ref(row: Mapping[str, Any]) -> tuple[str, str | None]:
    doc_no = str(row.get("doc_no") or row.get("doc_id") or "").strip() or "?"
    biz = row.get("biz_date")
    biz_s = str(biz)[:10] if biz not in (None, "") else None
    return doc_no, biz_s


def demo_amount_fixture(*, tenant_id: str = "demo-tenant") -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """含故意异常的演示快照：分位不一致 + 头行合计不符 + float 残留。"""
    headers = [
        {
            "tenant_id": tenant_id,
            "doc_id": "d-ok",
            "doc_no": "SO-OK-001",
            "biz_date": "2026-11-01",
            "total_amount_fen": 15000,
            "total_amount_yuan": 150.0,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "d-mismatch",
            "doc_no": "SO-BAD-FEN",
            "biz_date": "2026-11-02",
            "total_amount_fen": 15000,
            "total_amount_yuan": 149.99,  # 展示元与分不一致
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "d-float",
            "doc_no": "SO-BAD-FLOAT",
            "biz_date": "2026-11-03",
            "total_amount_fen": 88.5,  # float 残留（应为整分）
            "total_amount_yuan": 0.885,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "d-sum",
            "doc_no": "SO-BAD-SUM",
            "biz_date": "2026-11-04",
            "total_amount_fen": 10000,
            "total_amount_yuan": 100.0,
        },
    ]
    lines = [
        {
            "tenant_id": tenant_id,
            "doc_id": "d-ok",
            "doc_no": "SO-OK-001",
            "line_no": 1,
            "amount_fen": 15000,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "d-mismatch",
            "doc_no": "SO-BAD-FEN",
            "line_no": 1,
            "amount_fen": 15000,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "d-float",
            "doc_no": "SO-BAD-FLOAT",
            "line_no": 1,
            "amount_fen": 8850,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "d-sum",
            "doc_no": "SO-BAD-SUM",
            "line_no": 1,
            "amount_fen": 6000,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "d-sum",
            "doc_no": "SO-BAD-SUM",
            "line_no": 2,
            "amount_fen": 3000,  # 合计 9000 ≠ 头 10000
        },
    ]
    return headers, lines


def build_amount_consistency_report(
    *,
    tenant_id: str,
    headers: Sequence[Mapping[str, Any]] | None = None,
    lines: Sequence[Mapping[str, Any]] | None = None,
) -> AmountConsistencyReport:
    """扫描单据头/行：fen vs 展示元、头行合计、float 残留。"""
    headers = list(headers or [])
    lines = list(lines or [])
    anomalies: list[AmountAnomaly] = []

    # 按 doc_id / doc_no 汇总行金额
    sum_by_doc_id: dict[str, int] = {}
    sum_by_doc_no: dict[str, int] = {}
    for ln in lines:
        amt = _as_int_fen(ln.get("amount_fen"))
        if amt is None:
            continue
        doc_id = str(ln.get("doc_id") or "").strip()
        doc_no = str(ln.get("doc_no") or "").strip()
        if doc_id:
            sum_by_doc_id[doc_id] = sum_by_doc_id.get(doc_id, 0) + amt
        if doc_no:
            sum_by_doc_no[doc_no] = sum_by_doc_no.get(doc_no, 0) + amt

        # 行 float 残留
        raw_amt = ln.get("amount_fen")
        if isinstance(raw_amt, float):
            dno, biz = _doc_ref(ln)
            anomalies.append(
                AmountAnomaly(
                    kind="float_residue",
                    doc_no=dno,
                    biz_date=biz,
                    fen=_as_int_fen(raw_amt),
                    detail=f"line amount_fen is float: {raw_amt!r}",
                )
            )

    for hdr in headers:
        doc_no, biz = _doc_ref(hdr)
        fen_raw = hdr.get("total_amount_fen")
        fen = _as_int_fen(fen_raw)

        if isinstance(fen_raw, float):
            anomalies.append(
                AmountAnomaly(
                    kind="float_residue",
                    doc_no=doc_no,
                    biz_date=biz,
                    fen=fen,
                    yuan=_pick_yuan(hdr),
                    detail=f"header total_amount_fen is float: {fen_raw!r}",
                )
            )

        yuan = _pick_yuan(hdr)
        if yuan is not None and fen is not None:
            try:
                expected = yuan_to_fen(yuan)
            except Exception:  # noqa: BLE001 — 清洗拒绝也记异常
                expected = None
            if expected is None or expected != fen:
                anomalies.append(
                    AmountAnomaly(
                        kind="fen_yuan_mismatch",
                        doc_no=doc_no,
                        biz_date=biz,
                        fen=fen,
                        yuan=yuan,
                        expected_fen=expected,
                        detail=(
                            f"fen={fen} vs yuan={yuan!r}→{expected} "
                            f"(round-trip fail)"
                        ),
                    )
                )
        elif yuan is not None and fen is None:
            anomalies.append(
                AmountAnomaly(
                    kind="fen_missing",
                    doc_no=doc_no,
                    biz_date=biz,
                    yuan=yuan,
                    detail="display yuan present but total_amount_fen missing",
                )
            )

        # 头 vs 行合计
        doc_id = str(hdr.get("doc_id") or "").strip()
        line_sum: int | None = None
        if doc_id and doc_id in sum_by_doc_id:
            line_sum = sum_by_doc_id[doc_id]
        elif doc_no and doc_no in sum_by_doc_no:
            line_sum = sum_by_doc_no[doc_no]

        if fen is not None and line_sum is not None and fen != line_sum:
            anomalies.append(
                AmountAnomaly(
                    kind="header_line_sum_mismatch",
                    doc_no=doc_no,
                    biz_date=biz,
                    fen=fen,
                    line_sum_fen=line_sum,
                    detail=f"header fen={fen} != line sum={line_sum}",
                )
            )

    abnormal = sorted({a.doc_no for a in anomalies if a.doc_no and a.doc_no != "?"})
    return AmountConsistencyReport(
        tenant_id=tenant_id,
        checked_headers=len(headers),
        checked_lines=len(lines),
        anomalies=anomalies,
        abnormal_doc_nos=abnormal,
        ok=len(anomalies) == 0,
    )


def report_to_json(report: AmountConsistencyReport) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2)


def report_to_markdown(report: AmountConsistencyReport) -> str:
    d = report.as_dict()
    lines = [
        f"# 金额分位一致性 · {d['tenant_id']}",
        "",
        f"- 单据头检查：{d['checked_headers']}",
        f"- 单据行检查：{d['checked_lines']}",
        f"- 异常条数：{d['anomaly_count']}",
        f"- 异常单号：{', '.join(d['abnormal_doc_nos']) or '（无）'}",
        f"- 通过：{'是' if d['ok'] else '否'}",
        "",
    ]
    if report.anomalies:
        lines.extend(
            [
                "| 类型 | 单号 | 业务日 | fen | 展示元 | 说明 |",
                "|------|------|--------|-----|--------|------|",
            ]
        )
        for a in report.anomalies:
            lines.append(
                f"| `{a.kind}` | {a.doc_no} | {a.biz_date or '—'} | "
                f"{a.fen if a.fen is not None else '—'} | {a.yuan if a.yuan is not None else '—'} | "
                f"{a.detail} |"
            )
        lines.append("")
    return "\n".join(lines)
