"""Append-only audit sink (tech doc §8).

Event ``api.call`` is required for Sprint 3.1; in-memory sink for tests /
local demos. SQL ``006_audit_api_call.sql`` extends zz.audit_log CHECK.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Protocol
from uuid import uuid4


# 11 baseline types from 001 + api.call (Sprint 3)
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
    }
)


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


class AuditSink(Protocol):
    def emit(self, event: AuditEvent) -> None: ...


class MemoryAuditSink:
    """In-process audit log (append-only list)."""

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
