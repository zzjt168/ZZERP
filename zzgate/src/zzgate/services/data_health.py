"""租户数据健康报告（必做包 C / ZZ-16）。

评分维度：空值率、解析失败（死信/清洗拒绝）、负库存等。
输出 JSON / Markdown；对客交付物须脱敏（手机号、密钥、连接串不出报告）。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Sequence


REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "md_product": ("sku_code", "name"),
    "md_partner": ("partner_code", "name", "partner_role"),
    "doc_header": ("doc_no", "doc_type", "biz_date"),
    "stock": ("sku_code", "qty"),
}

# 权重：空值 / 解析失败 / 负库存 / 勾稽（单据行缺失）
_WEIGHTS = {
    "nulls": 0.30,
    "parse_failures": 0.30,
    "negative_stock": 0.25,
    "reconciliation": 0.15,
}


@dataclass
class DimensionScore:
    name: str
    score: int
    weight: float
    findings: int = 0
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HealthIssue:
    code: str
    severity: str  # info | warn | crit
    entity: str
    count: int
    sample_refs: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DataHealthReport:
    tenant_code: str
    score: int
    grade: str
    dimensions: list[DimensionScore]
    issues: list[HealthIssue]
    generated_at: str
    row_counts: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_code": self.tenant_code,
            "score": self.score,
            "grade": self.grade,
            "dimensions": [d.as_dict() for d in self.dimensions],
            "issues": [i.as_dict() for i in self.issues],
            "generated_at": self.generated_at,
            "row_counts": dict(self.row_counts),
            "notes": list(self.notes),
        }


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and value.strip() == "":
        return True
    return False


def _safe_ref(row: Mapping[str, Any], *keys: str) -> str:
    """业务引用脱敏：只用编码类字段，不含姓名/手机/密钥。"""
    for key in keys:
        val = row.get(key)
        if val is not None and str(val).strip():
            text = str(val).strip()
            if any(tok in key.lower() for tok in ("phone", "secret", "password", "dsn", "key")):
                continue
            if "@" in text or (text.isdigit() and len(text) >= 7):
                continue
            return text[:64]
    return "row"


def _clamp_score(value: float) -> int:
    return max(0, min(100, int(round(value))))


def _grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _score_nulls(
    products: Sequence[Mapping[str, Any]],
    partners: Sequence[Mapping[str, Any]],
    docs: Sequence[Mapping[str, Any]],
) -> tuple[DimensionScore, list[HealthIssue]]:
    issues: list[HealthIssue] = []
    total_cells = 0
    empty_cells = 0
    by_entity: dict[str, int] = {}

    def scan(entity: str, rows: Sequence[Mapping[str, Any]]) -> None:
        nonlocal total_cells, empty_cells
        fields = REQUIRED_FIELDS[entity]
        samples: list[str] = []
        for row in rows:
            for f in fields:
                total_cells += 1
                if _is_empty(row.get(f)):
                    empty_cells += 1
                    by_entity[entity] = by_entity.get(entity, 0) + 1
                    if len(samples) < 5:
                        samples.append(_safe_ref(row, "sku_code", "partner_code", "doc_no", "source_ref"))
        if by_entity.get(entity):
            issues.append(
                HealthIssue(
                    code="null_required",
                    severity="warn" if by_entity[entity] < 5 else "crit",
                    entity=entity,
                    count=by_entity[entity],
                    sample_refs=samples,
                )
            )

    scan("md_product", products)
    scan("md_partner", partners)
    scan("doc_header", docs)

    rate = (empty_cells / total_cells) if total_cells else 0.0
    score = _clamp_score(100 * (1.0 - min(1.0, rate * 4)))  # 25% 空值 → 0
    dim = DimensionScore(
        name="nulls",
        score=score,
        weight=_WEIGHTS["nulls"],
        findings=empty_cells,
        detail=f"required_empty={empty_cells}/{total_cells}",
    )
    return dim, issues


def _score_parse_failures(
    dead_letters: Sequence[Mapping[str, Any]] | None,
    quality: Mapping[str, Any] | None,
) -> tuple[DimensionScore, list[HealthIssue]]:
    issues: list[HealthIssue] = []
    dlq = list(dead_letters or [])
    rejected = int((quality or {}).get("rows_rejected") or 0)
    findings = len(dlq) + rejected
    samples = []
    for row in dlq[:5]:
        samples.append(_safe_ref(row, "source_ref", "entity", "error_code"))
    if findings:
        issues.append(
            HealthIssue(
                code="parse_failure",
                severity="crit" if findings >= 10 else "warn",
                entity="sync_dead_letter",
                count=findings,
                sample_refs=samples,
            )
        )
    # 每条失败扣 8 分，封顶扣完
    score = _clamp_score(100 - findings * 8)
    dim = DimensionScore(
        name="parse_failures",
        score=score,
        weight=_WEIGHTS["parse_failures"],
        findings=findings,
        detail=f"dlq={len(dlq)} rejected={rejected}",
    )
    return dim, issues


def _stock_qty(row: Mapping[str, Any]) -> float | None:
    for key in ("qty", "qty_on_hand", "qty_available"):
        if key not in row:
            continue
        qty = row.get(key)
        if qty is None or (isinstance(qty, str) and qty.strip() == ""):
            continue
        try:
            return float(qty)
        except (TypeError, ValueError):
            return None
    return None


def _score_negative_stock(
    stock: Sequence[Mapping[str, Any]],
) -> tuple[DimensionScore, list[HealthIssue]]:
    issues: list[HealthIssue] = []
    negatives = []
    for row in stock:
        q = _stock_qty(row)
        if q is not None and q < 0:
            negatives.append(row)
    if negatives:
        issues.append(
            HealthIssue(
                code="negative_stock",
                severity="crit",
                entity="stock",
                count=len(negatives),
                sample_refs=[_safe_ref(r, "sku_code", "warehouse_code") for r in negatives[:5]],
            )
        )
    n = len(negatives)
    total = len(stock) or 1
    score = _clamp_score(100 * (1.0 - n / total)) if stock else 100
    if n and score > 40:
        score = min(score, 40)  # 有负库存时上限 40
    if n:
        score = min(score, max(0, 100 - n * 15))
    dim = DimensionScore(
        name="negative_stock",
        score=score,
        weight=_WEIGHTS["negative_stock"],
        findings=n,
        detail=f"negative_rows={n}/{len(stock)}",
    )
    return dim, issues


def _score_reconciliation(
    docs: Sequence[Mapping[str, Any]],
    lines: Sequence[Mapping[str, Any]] | None,
) -> tuple[DimensionScore, list[HealthIssue]]:
    """简易勾稽：有头无行 / 行引用缺失单据号。"""
    issues: list[HealthIssue] = []
    line_rows = list(lines or [])
    if not docs:
        return (
            DimensionScore(
                name="reconciliation",
                score=100,
                weight=_WEIGHTS["reconciliation"],
                findings=0,
                detail="no_docs",
            ),
            issues,
        )
    doc_nos = {str(d.get("doc_no")) for d in docs if d.get("doc_no")}
    line_doc_nos = {str(ln.get("doc_no")) for ln in line_rows if ln.get("doc_no")}
    orphan_headers = sorted(doc_nos - line_doc_nos) if line_rows else []
    orphan_lines = sorted(line_doc_nos - doc_nos)
    findings = len(orphan_headers) + len(orphan_lines)
    if findings:
        issues.append(
            HealthIssue(
                code="doc_line_mismatch",
                severity="warn",
                entity="doc_header",
                count=findings,
                sample_refs=(orphan_headers + orphan_lines)[:5],
            )
        )
    score = _clamp_score(100 - findings * 10)
    dim = DimensionScore(
        name="reconciliation",
        score=score,
        weight=_WEIGHTS["reconciliation"],
        findings=findings,
        detail=f"orphan_headers={len(orphan_headers)} orphan_lines={len(orphan_lines)}",
    )
    return dim, issues


def build_data_health_report(
    *,
    tenant_code: str,
    products: Sequence[Mapping[str, Any]] | None = None,
    partners: Sequence[Mapping[str, Any]] | None = None,
    docs: Sequence[Mapping[str, Any]] | None = None,
    lines: Sequence[Mapping[str, Any]] | None = None,
    stock: Sequence[Mapping[str, Any]] | None = None,
    dead_letters: Sequence[Mapping[str, Any]] | None = None,
    quality: Mapping[str, Any] | None = None,
    generated_at: datetime | None = None,
) -> DataHealthReport:
    """对内存快照评分；不读真实客户库、不输出敏感字段。"""
    products = list(products or [])
    partners = list(partners or [])
    docs = list(docs or [])
    stock = list(stock or [])
    ts = (generated_at or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")

    dims: list[DimensionScore] = []
    issues: list[HealthIssue] = []

    d1, i1 = _score_nulls(products, partners, docs)
    dims.append(d1)
    issues.extend(i1)

    d2, i2 = _score_parse_failures(dead_letters, quality)
    dims.append(d2)
    issues.extend(i2)

    d3, i3 = _score_negative_stock(stock)
    dims.append(d3)
    issues.extend(i3)

    d4, i4 = _score_reconciliation(docs, lines)
    dims.append(d4)
    issues.extend(i4)

    overall = sum(d.score * d.weight for d in dims)
    score = _clamp_score(overall)
    notes = [
        "报告已脱敏：仅含编码类 sample_refs，不含手机号/密钥/连接串。",
        "负库存、空值、解析失败为上线前对客交付检查项。",
    ]
    return DataHealthReport(
        tenant_code=tenant_code or "unknown",
        score=score,
        grade=_grade(score),
        dimensions=dims,
        issues=issues,
        generated_at=ts,
        row_counts={
            "md_product": len(products),
            "md_partner": len(partners),
            "doc_header": len(docs),
            "doc_line": len(lines or []),
            "stock": len(stock),
            "sync_dead_letter": len(dead_letters or []),
        },
        notes=notes,
    )


def report_to_json(report: DataHealthReport, *, indent: int = 2) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=indent)


def report_to_markdown(report: DataHealthReport) -> str:
    lines = [
        f"# 数据健康报告 · `{report.tenant_code}`",
        "",
        f"- 生成时间（UTC）：{report.generated_at}",
        f"- 总分：**{report.score}** / 100（等级 {report.grade}）",
        "",
        "## 行数",
        "",
    ]
    for k, v in report.row_counts.items():
        lines.append(f"- {k}: {v}")
    lines.extend(["", "## 维度评分", ""])
    lines.append("| 维度 | 分 | 权重 | 发现数 | 说明 |")
    lines.append("|------|----|------|--------|------|")
    for d in report.dimensions:
        lines.append(
            f"| {d.name} | {d.score} | {d.weight:.2f} | {d.findings} | {d.detail} |"
        )
    lines.extend(["", "## 问题清单", ""])
    if not report.issues:
        lines.append("_无问题_")
    else:
        for issue in report.issues:
            refs = ", ".join(issue.sample_refs) if issue.sample_refs else "-"
            lines.append(
                f"- `{issue.code}` [{issue.severity}] {issue.entity} ×{issue.count} · 样本: {refs}"
            )
    lines.extend(["", "## 备注", ""])
    for note in report.notes:
        lines.append(f"- {note}")
    lines.append("")
    return "\n".join(lines)


def assert_report_desensitized(report: DataHealthReport) -> None:
    """单测用：报告全文不得出现常见敏感形态。"""
    blob = report_to_json(report) + report_to_markdown(report)
    lowered = blob.lower()
    for banned in ("password", "zz_master_key", "postgresql+psycopg://", "api_key="):
        if banned in lowered:
            raise AssertionError(f"report leaked sensitive token: {banned}")
