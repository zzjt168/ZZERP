"""同步失败自动摘要工单（包 L）：死信聚合 → 运维可读 Markdown。

旁路只读；不写客户原 ERP；无真实密钥。
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Protocol
from uuid import uuid4


class DeadLetterLike(Protocol):
    dlq_id: str
    tenant_id: str
    entity: str
    error_code: str | None
    error_message: str
    status: str
    source_ref: str | None
    retry_count: int

    def as_dict(self) -> dict[str, Any]: ...


@dataclass
class FailureBucket:
    tenant_id: str
    entity: str
    error_code: str
    count: int
    sample_messages: list[str] = field(default_factory=list)
    sample_refs: list[str] = field(default_factory=list)
    dlq_ids: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "entity": self.entity,
            "error_code": self.error_code,
            "count": self.count,
            "sample_messages": list(self.sample_messages),
            "sample_refs": list(self.sample_refs),
            "dlq_ids": list(self.dlq_ids),
        }


@dataclass
class SyncFailureTicket:
    ticket_id: str
    title: str
    tenant_id: str | None
    status_filter: str
    open_count: int
    bucket_count: int
    buckets: list[FailureBucket]
    generated_at: str
    severity: str  # info | warn | critical
    summary: str
    markdown: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "ticket_id": self.ticket_id,
            "title": self.title,
            "tenant_id": self.tenant_id,
            "status_filter": self.status_filter,
            "open_count": self.open_count,
            "bucket_count": self.bucket_count,
            "buckets": [b.as_dict() for b in self.buckets],
            "generated_at": self.generated_at,
            "severity": self.severity,
            "summary": self.summary,
            "markdown": self.markdown,
        }


def _iter_items(dead_letters: Any) -> list[Any]:
    if dead_letters is None:
        return []
    if hasattr(dead_letters, "list"):
        return list(
            dead_letters.list(tenant_id=None, status=None, entity=None, limit=10_000)
        )
    if hasattr(dead_letters, "items"):
        items = dead_letters.items
        return list(items() if callable(items) else items)
    if isinstance(dead_letters, Iterable):
        return list(dead_letters)
    return []


def _severity(open_count: int) -> str:
    if open_count >= 10:
        return "critical"
    if open_count >= 3:
        return "warn"
    return "info"


def _render_markdown(ticket: SyncFailureTicket) -> str:
    lines = [
        f"# {ticket.title}",
        "",
        f"- ticket_id: `{ticket.ticket_id}`",
        f"- generated_at: `{ticket.generated_at}`",
        f"- severity: **{ticket.severity}**",
        f"- tenant: `{ticket.tenant_id or '*'}`",
        f"- status_filter: `{ticket.status_filter}`",
        f"- open_count: **{ticket.open_count}**",
        f"- buckets: {ticket.bucket_count}",
        "",
        "## 摘要",
        "",
        ticket.summary,
        "",
        "## 聚合分组（entity × error_code）",
        "",
    ]
    if not ticket.buckets:
        lines.append("_无死信；无需处理。_")
        lines.append("")
        return "\n".join(lines)

    lines.append("| tenant | entity | error_code | count | sample |")
    lines.append("|--------|--------|------------|------:|--------|")
    for b in ticket.buckets:
        sample = (b.sample_messages[0] if b.sample_messages else "").replace("|", "/")
        if len(sample) > 80:
            sample = sample[:77] + "..."
        lines.append(
            f"| `{b.tenant_id}` | `{b.entity}` | `{b.error_code}` | {b.count} | {sample} |"
        )
    lines.append("")
    lines.append("## 建议动作")
    lines.append("")
    lines.append("1. 按 bucket 优先处理 count 最高的实体/错误码。")
    lines.append("2. 映射/清洗问题：跑 `mapping-wizard` / `sync-dry-run` 核对。")
    lines.append("3. 确认后 `POST /api/v1/ops/dead-letters/{id}/resolve` 或 replay。")
    lines.append("4. 旁路只读：禁止对客户原 ERP 做写入修复。")
    lines.append("")
    return "\n".join(lines)


def build_sync_failure_ticket(
    dead_letters: Any,
    *,
    tenant_id: str | None = None,
    status: str = "open",
    sample_limit: int = 3,
    ticket_id: str | None = None,
    now: datetime | None = None,
) -> SyncFailureTicket:
    """聚合死信 → 运维工单（含 Markdown）。"""
    now = now or datetime.now(timezone.utc)
    generated = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = _iter_items(dead_letters)
    filtered: list[Any] = []
    for it in items:
        tid = getattr(it, "tenant_id", None)
        if isinstance(it, dict):
            tid = it.get("tenant_id")
            st = it.get("status", "open")
            entity = str(it.get("entity") or "unknown")
            err = str(it.get("error_code") or "UNSPECIFIED")
            msg = str(it.get("error_message") or "")
            ref = it.get("source_ref")
            dlq_id = str(it.get("dlq_id") or "")
        else:
            st = getattr(it, "status", "open")
            entity = str(getattr(it, "entity", None) or "unknown")
            err = str(getattr(it, "error_code", None) or "UNSPECIFIED")
            msg = str(getattr(it, "error_message", None) or "")
            ref = getattr(it, "source_ref", None)
            dlq_id = str(getattr(it, "dlq_id", "") or "")
        if tenant_id and tid != tenant_id:
            continue
        if status and st != status:
            continue
        filtered.append(
            {
                "tenant_id": str(tid or ""),
                "entity": entity,
                "error_code": err,
                "error_message": msg,
                "source_ref": ref,
                "dlq_id": dlq_id,
            }
        )

    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in filtered:
        key = (row["tenant_id"], row["entity"], row["error_code"])
        groups[key].append(row)

    buckets: list[FailureBucket] = []
    for (tid, entity, err), rows in sorted(
        groups.items(), key=lambda kv: (-len(kv[1]), kv[0][0], kv[0][1], kv[0][2])
    ):
        msgs: list[str] = []
        refs: list[str] = []
        ids: list[str] = []
        for r in rows:
            if r["error_message"] and r["error_message"] not in msgs and len(msgs) < sample_limit:
                msgs.append(r["error_message"])
            if r["source_ref"] and str(r["source_ref"]) not in refs and len(refs) < sample_limit:
                refs.append(str(r["source_ref"]))
            if r["dlq_id"] and len(ids) < 20:
                ids.append(r["dlq_id"])
        buckets.append(
            FailureBucket(
                tenant_id=tid,
                entity=entity,
                error_code=err,
                count=len(rows),
                sample_messages=msgs,
                sample_refs=refs,
                dlq_ids=ids,
            )
        )

    open_count = len(filtered)
    sev = _severity(open_count)
    top = buckets[0] if buckets else None
    if open_count == 0:
        summary = "当前无符合条件的同步死信；系统健康。"
    else:
        summary = (
            f"共 {open_count} 条死信，分 {len(buckets)} 组；"
            f"最高频：{top.entity}/{top.error_code} ×{top.count}。"
            if top
            else f"共 {open_count} 条死信。"
        )

    title = f"ZZGate 同步失败摘要工单 · {generated[:10]}"
    ticket = SyncFailureTicket(
        ticket_id=ticket_id or str(uuid4()),
        title=title,
        tenant_id=tenant_id,
        status_filter=status,
        open_count=open_count,
        bucket_count=len(buckets),
        buckets=buckets,
        generated_at=generated,
        severity=sev,
        summary=summary,
        markdown="",  # filled below
    )
    ticket.markdown = _render_markdown(ticket)
    return ticket


def ticket_to_json(ticket: SyncFailureTicket) -> str:
    return json.dumps(ticket.as_dict(), ensure_ascii=False, indent=2)


def ticket_to_markdown(ticket: SyncFailureTicket) -> str:
    return ticket.markdown if ticket.markdown.endswith("\n") else ticket.markdown + "\n"


__all__ = [
    "FailureBucket",
    "SyncFailureTicket",
    "build_sync_failure_ticket",
    "ticket_to_json",
    "ticket_to_markdown",
]
