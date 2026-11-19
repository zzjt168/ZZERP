"""重复单号 / 幽灵行扫描（必做包 N / 第 5 项）。

在 UDM 快照内自洽检查：同键重复单据头、跨日同号（提示）、
无头幽灵行、无行孤儿头。旁路只读；不依赖源端；无真实密钥。
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

__all__ = [
    "IntegrityFinding",
    "UdmIntegrityReport",
    "build_udm_integrity_report",
    "demo_integrity_fixture",
    "report_to_json",
    "report_to_markdown",
]


@dataclass
class IntegrityFinding:
    kind: str  # duplicate_doc_key | duplicate_doc_no | ghost_line | orphan_header
    doc_no: str
    biz_date: str | None = None
    doc_id: str | None = None
    line_no: int | None = None
    count: int = 1
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "doc_no": self.doc_no,
            "biz_date": self.biz_date,
            "doc_id": self.doc_id,
            "line_no": self.line_no,
            "count": self.count,
            "detail": self.detail,
        }


@dataclass
class UdmIntegrityReport:
    tenant_id: str
    header_count: int = 0
    line_count: int = 0
    findings: list[IntegrityFinding] = field(default_factory=list)
    duplicate_doc_nos: list[str] = field(default_factory=list)
    ghost_doc_nos: list[str] = field(default_factory=list)
    ok: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "udm_integrity",
            "tenant_id": self.tenant_id,
            "header_count": self.header_count,
            "line_count": self.line_count,
            "finding_count": len(self.findings),
            "duplicate_doc_nos": list(self.duplicate_doc_nos),
            "ghost_doc_nos": list(self.ghost_doc_nos),
            "ok": self.ok,
            "findings": [f.as_dict() for f in self.findings],
        }


def _biz(value: Any) -> str | None:
    if value is None or value == "":
        return None
    return str(value).strip()[:10]


def _doc_no(row: Mapping[str, Any]) -> str:
    return str(row.get("doc_no") or "").strip()


def demo_integrity_fixture(
    *, tenant_id: str = "demo-tenant"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """故意含重复单号与幽灵行的演示快照。"""
    headers = [
        {
            "tenant_id": tenant_id,
            "doc_id": "h1",
            "doc_no": "SO-DUP-001",
            "biz_date": "2026-11-01",
            "total_amount_fen": 100,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "h1b",
            "doc_no": "SO-DUP-001",
            "biz_date": "2026-11-01",  # 同日同号重复
            "total_amount_fen": 200,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "h2",
            "doc_no": "SO-OK-002",
            "biz_date": "2026-11-02",
            "total_amount_fen": 300,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "h3",
            "doc_no": "SO-ORPHAN-003",
            "biz_date": "2026-11-03",
            "total_amount_fen": 50,
        },
    ]
    lines = [
        {
            "tenant_id": tenant_id,
            "doc_id": "h2",
            "doc_no": "SO-OK-002",
            "line_no": 1,
            "amount_fen": 300,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "ghost-id",
            "doc_no": "SO-GHOST-999",
            "line_no": 1,
            "amount_fen": 1,
        },
        {
            "tenant_id": tenant_id,
            "doc_id": "ghost-id-2",
            "doc_no": "",
            "line_no": 2,
            "amount_fen": 2,
        },
    ]
    return headers, lines


def build_udm_integrity_report(
    *,
    tenant_id: str,
    headers: Sequence[Mapping[str, Any]] | None = None,
    lines: Sequence[Mapping[str, Any]] | None = None,
    flag_cross_date_dup: bool = True,
) -> UdmIntegrityReport:
    """UDM 内自洽：重复单号 + 幽灵行 + 孤儿头。"""
    headers = list(headers or [])
    lines = list(lines or [])
    findings: list[IntegrityFinding] = []

    # --- 重复：同 (doc_no, biz_date) ---
    key_buckets: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    by_doc_no: dict[str, set[str]] = defaultdict(set)
    header_ids: set[str] = set()
    header_nos: set[str] = set()

    for hdr in headers:
        doc_no = _doc_no(hdr)
        biz = _biz(hdr.get("biz_date")) or ""
        doc_id = str(hdr.get("doc_id") or "").strip()
        if doc_id:
            header_ids.add(doc_id)
        if doc_no:
            header_nos.add(doc_no)
            key_buckets[(doc_no, biz)].append(hdr)
            if biz:
                by_doc_no[doc_no].add(biz)

    for (doc_no, biz), rows in sorted(key_buckets.items()):
        if len(rows) > 1:
            findings.append(
                IntegrityFinding(
                    kind="duplicate_doc_key",
                    doc_no=doc_no,
                    biz_date=biz or None,
                    count=len(rows),
                    detail=f"same (doc_no,biz_date) appears {len(rows)} times",
                )
            )

    if flag_cross_date_dup:
        for doc_no, dates in sorted(by_doc_no.items()):
            if len(dates) > 1:
                findings.append(
                    IntegrityFinding(
                        kind="duplicate_doc_no",
                        doc_no=doc_no,
                        count=len(dates),
                        detail=f"doc_no reused across dates: {', '.join(sorted(dates))}",
                    )
                )

    # --- 幽灵行：doc_id / doc_no 对不上头 ---
    line_nos_by_header: set[str] = set()
    line_ids_linked: set[str] = set()
    for ln in lines:
        doc_no = _doc_no(ln)
        doc_id = str(ln.get("doc_id") or "").strip()
        biz = _biz(ln.get("biz_date"))
        line_no_raw = ln.get("line_no")
        try:
            line_no = int(line_no_raw) if line_no_raw is not None else None
        except (TypeError, ValueError):
            line_no = None

        linked = False
        if doc_id and doc_id in header_ids:
            linked = True
            line_ids_linked.add(doc_id)
            if doc_no:
                line_nos_by_header.add(doc_no)
        elif doc_no and doc_no in header_nos:
            linked = True
            line_nos_by_header.add(doc_no)

        if not linked:
            findings.append(
                IntegrityFinding(
                    kind="ghost_line",
                    doc_no=doc_no or (doc_id or "?"),
                    biz_date=biz,
                    doc_id=doc_id or None,
                    line_no=line_no,
                    detail="line references missing header (doc_id/doc_no)",
                )
            )

    # --- 孤儿头：有头无行（仅当传入 lines 非空时有意义） ---
    if lines:
        for hdr in headers:
            doc_no = _doc_no(hdr)
            doc_id = str(hdr.get("doc_id") or "").strip()
            has_line = (doc_id and doc_id in line_ids_linked) or (
                doc_no and doc_no in line_nos_by_header
            )
            if not has_line:
                findings.append(
                    IntegrityFinding(
                        kind="orphan_header",
                        doc_no=doc_no or doc_id or "?",
                        biz_date=_biz(hdr.get("biz_date")),
                        doc_id=doc_id or None,
                        detail="header has no matching lines",
                    )
                )

    dup_nos = sorted(
        {
            f.doc_no
            for f in findings
            if f.kind in ("duplicate_doc_key", "duplicate_doc_no") and f.doc_no
        }
    )
    ghost_nos = sorted(
        {f.doc_no for f in findings if f.kind == "ghost_line" and f.doc_no and f.doc_no != "?"}
    )
    return UdmIntegrityReport(
        tenant_id=tenant_id,
        header_count=len(headers),
        line_count=len(lines),
        findings=findings,
        duplicate_doc_nos=dup_nos,
        ghost_doc_nos=ghost_nos,
        ok=len(findings) == 0,
    )


def report_to_json(report: UdmIntegrityReport) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2)


def report_to_markdown(report: UdmIntegrityReport) -> str:
    d = report.as_dict()
    lines_out = [
        f"# UDM 自洽扫描 · {d['tenant_id']}",
        "",
        f"- 单据头：{d['header_count']}",
        f"- 单据行：{d['line_count']}",
        f"- 发现条数：{d['finding_count']}",
        f"- 重复单号：{', '.join(d['duplicate_doc_nos']) or '（无）'}",
        f"- 幽灵行单号：{', '.join(d['ghost_doc_nos']) or '（无）'}",
        f"- 通过：{'是' if d['ok'] else '否'}",
        "",
    ]
    if report.findings:
        lines_out.extend(
            [
                "| 类型 | 单号 | 业务日 | 次数 | 说明 |",
                "|------|------|--------|------|------|",
            ]
        )
        for f in report.findings:
            lines_out.append(
                f"| `{f.kind}` | {f.doc_no} | {f.biz_date or '—'} | {f.count} | {f.detail} |"
            )
        lines_out.append("")
    return "\n".join(lines_out)
