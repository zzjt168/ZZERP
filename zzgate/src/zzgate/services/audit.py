"""Append-only audit sink（§8）+ 查询/导出（包 B）。

Sprint 3.1：``api.call`` 网关审计（MemoryAuditSink / emit_api_call）。
包 B：按 request_id/tenant/时间查询与导出；导出动作写 ``admin.change``。
"""

from __future__ import annotations

import csv
import io
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Iterable, Protocol
from uuid import uuid4

# 001 基线 11 类 + Sprint 3 api.call + 包 N md.change
AUDIT_EVENT_TYPES = frozenset(
    {
        "auth.ok",
        "auth.fail",
        "api.access",
        "api.deny",
        "api.call",
        "sync.start",
        "sync.end",
        "sync.fail",
        "ai.query",
        "ai.alert",
        "admin.change",
        "secret.rotate",
        "md.change",
    }
)

AUDIT_EXPORT_EVENT = "admin.change"
AUDIT_EXPORT_ACTION = "audit.export"
AUDIT_EXPORT_BY_ACTOR_ACTION = "audit.export.by_actor"


def _parse_ts(value: str | datetime | float | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    s = str(value).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _to_epoch(value: datetime | float | None) -> float:
    if value is None:
        return time.time()
    if isinstance(value, (int, float)):
        return float(value)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.timestamp()


@dataclass
class AuditEvent:
    event_type: str
    tenant_id: str | None = None
    actor: str | None = None
    request_id: str | None = None
    resource: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)
    audit_id: str = field(default_factory=lambda: str(uuid4()))
    created_at: float = field(default_factory=time.time)

    def as_dict(self) -> dict[str, Any]:
        created = datetime.fromtimestamp(self.created_at, tz=timezone.utc)
        return {
            "audit_id": self.audit_id,
            "event_type": self.event_type,
            "tenant_id": self.tenant_id,
            "actor": self.actor,
            "request_id": self.request_id,
            "resource": self.resource,
            "detail": self.detail,
            "created_at": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }


AuditRecord = AuditEvent


class AuditSink(Protocol):
    def emit(self, event: AuditEvent) -> None: ...


class MemoryAuditSink:
    """进程内审计库：append-only；兼查询/导出。"""

    def __init__(self) -> None:
        self.events: list[AuditEvent] = []
        self._lock = Lock()

    def emit(self, event: AuditEvent) -> None:
        if event.event_type not in AUDIT_EVENT_TYPES:
            raise ValueError(f"unsupported audit event_type: {event.event_type}")
        with self._lock:
            self.events.append(event)

    def clear(self) -> None:
        with self._lock:
            self.events.clear()

    def of_type(self, event_type: str) -> list[AuditEvent]:
        with self._lock:
            return [e for e in self.events if e.event_type == event_type]

    def append(
        self,
        *,
        event_type: str,
        tenant_id: str | None = None,
        actor: str | None = None,
        request_id: str | None = None,
        resource: str | None = None,
        detail: dict[str, Any] | None = None,
        created_at: datetime | float | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            event_type=event_type,
            tenant_id=tenant_id,
            actor=actor,
            request_id=request_id,
            resource=resource,
            detail=dict(detail or {}),
            created_at=_to_epoch(created_at),
        )
        self.emit(event)
        return event

    def query(
        self,
        *,
        request_id: str | None = None,
        tenant_id: str | None = None,
        event_type: str | None = None,
        actor: str | None = None,
        time_from: str | datetime | float | None = None,
        time_to: str | datetime | float | None = None,
        limit: int = 200,
    ) -> list[AuditEvent]:
        t0 = _parse_ts(time_from)
        t1 = _parse_ts(time_to)
        actor_key = (actor or "").strip()
        with self._lock:
            items = list(self.events)
        out: list[AuditEvent] = []
        for rec in sorted(items, key=lambda r: r.created_at, reverse=True):
            if request_id and rec.request_id != request_id:
                continue
            if tenant_id and rec.tenant_id != tenant_id:
                continue
            if event_type and rec.event_type != event_type:
                continue
            if actor_key and (rec.actor or "") != actor_key:
                continue
            created = datetime.fromtimestamp(rec.created_at, tz=timezone.utc)
            if t0 and created < t0:
                continue
            if t1 and created > t1:
                continue
            out.append(rec)
            if len(out) >= max(1, limit):
                break
        return out

    @property
    def items(self) -> list[AuditEvent]:
        with self._lock:
            return list(self.events)

    def purge_older_than(
        self, cutoff: datetime | float, *, dry_run: bool = True
    ) -> tuple[int, list[str]]:
        """按 created_at 清理早于 cutoff 的审计；返回 (匹配数, 样例 audit_id)。

        dry_run=True 时只统计不删除（包 H 默认）。
        """
        cutoff_epoch = _to_epoch(cutoff) if not isinstance(cutoff, (int, float)) else float(cutoff)
        with self._lock:
            victims = [e for e in self.events if e.created_at < cutoff_epoch]
            sample = [e.audit_id for e in victims[:10]]
            matched = len(victims)
            if not dry_run and victims:
                drop_ids = {e.audit_id for e in victims}
                self.events = [e for e in self.events if e.audit_id not in drop_ids]
            return matched, sample


MemoryAuditStore = MemoryAuditSink

_default_sink = MemoryAuditSink()


def get_audit_sink() -> MemoryAuditSink:
    return _default_sink


def reset_audit_sink() -> MemoryAuditSink:
    global _default_sink
    _default_sink = MemoryAuditSink()
    return _default_sink


def emit_api_call(
    *,
    tenant_id: str | None,
    actor: str | None,
    request_id: str | None,
    method: str,
    path: str,
    status_code: int,
    code: int,
    sink: AuditSink | None = None,
) -> None:
    (sink or get_audit_sink()).emit(
        AuditEvent(
            event_type="api.call",
            tenant_id=tenant_id,
            actor=actor,
            request_id=request_id,
            resource=f"{method.upper()} {path}",
            detail={"http_status": status_code, "code": code},
        )
    )


def records_to_json(records: Iterable[AuditEvent]) -> str:
    return json.dumps([r.as_dict() for r in records], ensure_ascii=False, indent=2)


def records_to_csv(records: Iterable[AuditEvent]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            "audit_id",
            "event_type",
            "tenant_id",
            "actor",
            "request_id",
            "resource",
            "created_at",
            "detail",
        ],
    )
    writer.writeheader()
    for r in records:
        d = r.as_dict()
        writer.writerow(
            {
                **{k: d.get(k) for k in writer.fieldnames if k != "detail"},
                "detail": json.dumps(d.get("detail") or {}, ensure_ascii=False),
            }
        )
    return buf.getvalue()


def export_audit(
    store: MemoryAuditSink,
    *,
    fmt: str = "json",
    request_id: str | None = None,
    tenant_id: str | None = None,
    event_type: str | None = None,
    filter_actor: str | None = None,
    time_from: str | datetime | float | None = None,
    time_to: str | datetime | float | None = None,
    limit: int = 1000,
    actor: str | None = "ops",
    export_request_id: str | None = None,
) -> tuple[str, AuditEvent, list[AuditEvent]]:
    """查询 + 导出；导出动作写入一条 admin.change 审计。

    ``filter_actor``：按操作人过滤（包 U）；``actor`` 为执行导出的操作者。
    """
    rows = store.query(
        request_id=request_id,
        tenant_id=tenant_id,
        event_type=event_type,
        actor=filter_actor,
        time_from=time_from,
        time_to=time_to,
        limit=limit,
    )
    fmt_l = (fmt or "json").lower()
    if fmt_l == "csv":
        body = records_to_csv(rows)
    elif fmt_l == "json":
        body = records_to_json(rows)
    else:
        raise ValueError(f"unsupported export format: {fmt}")

    action = (
        AUDIT_EXPORT_BY_ACTOR_ACTION
        if (filter_actor or "").strip()
        else AUDIT_EXPORT_ACTION
    )
    trail = store.append(
        event_type=AUDIT_EXPORT_EVENT,
        tenant_id=tenant_id,
        actor=actor,
        request_id=export_request_id,
        resource="audit.export",
        detail={
            "action": action,
            "format": fmt_l,
            "row_count": len(rows),
            "filters": {
                "request_id": request_id,
                "tenant_id": tenant_id,
                "event_type": event_type,
                "actor": filter_actor,
                "time_from": str(time_from) if time_from else None,
                "time_to": str(time_to) if time_to else None,
            },
        },
    )
    return body, trail, rows
