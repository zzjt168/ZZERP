"""结构化请求日志（包 L）：按 request_id 检索与导出。

与审计 sink 并列：审计是事件流；本模块存 HTTP 结构化字段，便于排查单次请求。
旁路只读；无真实密钥。
"""

from __future__ import annotations

import csv
import io
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Iterable
from uuid import uuid4

REQUEST_LOG_EXPORT_ACTION = "request_log.export"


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
class RequestLogRecord:
    """单次 HTTP 请求的结构化日志行。"""

    request_id: str
    method: str
    path: str
    status_code: int
    business_code: int | None = None
    tenant_id: str | None = None
    actor: str | None = None
    duration_ms: float | None = None
    query: str | None = None
    log_id: str = field(default_factory=lambda: str(uuid4()))
    created_at: float = field(default_factory=time.time)
    extra: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        created = datetime.fromtimestamp(self.created_at, tz=timezone.utc)
        return {
            "log_id": self.log_id,
            "request_id": self.request_id,
            "tenant_id": self.tenant_id,
            "actor": self.actor,
            "method": self.method.upper(),
            "path": self.path,
            "query": self.query,
            "status_code": self.status_code,
            "business_code": self.business_code,
            "duration_ms": self.duration_ms,
            "created_at": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "extra": dict(self.extra),
        }


class MemoryRequestLogStore:
    """进程内请求日志：append-only；按 request_id 检索。"""

    def __init__(self) -> None:
        self.records: list[RequestLogRecord] = []
        self._lock = Lock()

    def append(self, record: RequestLogRecord) -> RequestLogRecord:
        with self._lock:
            self.records.append(record)
        return record

    def record(
        self,
        *,
        request_id: str,
        method: str,
        path: str,
        status_code: int,
        business_code: int | None = None,
        tenant_id: str | None = None,
        actor: str | None = None,
        duration_ms: float | None = None,
        query: str | None = None,
        created_at: datetime | float | None = None,
        extra: dict[str, Any] | None = None,
    ) -> RequestLogRecord:
        rec = RequestLogRecord(
            request_id=request_id,
            method=method,
            path=path,
            status_code=status_code,
            business_code=business_code,
            tenant_id=tenant_id,
            actor=actor,
            duration_ms=duration_ms,
            query=query,
            created_at=_to_epoch(created_at),
            extra=dict(extra or {}),
        )
        return self.append(rec)

    def clear(self) -> None:
        with self._lock:
            self.records.clear()

    @property
    def items(self) -> list[RequestLogRecord]:
        with self._lock:
            return list(self.records)

    def query(
        self,
        *,
        request_id: str | None = None,
        tenant_id: str | None = None,
        path_prefix: str | None = None,
        time_from: str | datetime | float | None = None,
        time_to: str | datetime | float | None = None,
        limit: int = 200,
    ) -> list[RequestLogRecord]:
        t0 = _parse_ts(time_from)
        t1 = _parse_ts(time_to)
        with self._lock:
            items = list(self.records)
        out: list[RequestLogRecord] = []
        for rec in sorted(items, key=lambda r: r.created_at, reverse=True):
            if request_id and rec.request_id != request_id:
                continue
            if tenant_id and rec.tenant_id != tenant_id:
                continue
            if path_prefix and not rec.path.startswith(path_prefix):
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


_default_store = MemoryRequestLogStore()


def get_request_log_store() -> MemoryRequestLogStore:
    return _default_store


def reset_request_log_store() -> MemoryRequestLogStore:
    global _default_store
    _default_store = MemoryRequestLogStore()
    return _default_store


def records_to_json(records: Iterable[RequestLogRecord]) -> str:
    return json.dumps([r.as_dict() for r in records], ensure_ascii=False, indent=2)


def records_to_ndjson(records: Iterable[RequestLogRecord]) -> str:
    lines = [json.dumps(r.as_dict(), ensure_ascii=False) for r in records]
    return "\n".join(lines) + ("\n" if lines else "")


def records_to_csv(records: Iterable[RequestLogRecord]) -> str:
    buf = io.StringIO()
    fields = [
        "log_id",
        "request_id",
        "tenant_id",
        "actor",
        "method",
        "path",
        "query",
        "status_code",
        "business_code",
        "duration_ms",
        "created_at",
        "extra",
    ]
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for r in records:
        d = r.as_dict()
        writer.writerow(
            {
                **{k: d.get(k) for k in fields if k != "extra"},
                "extra": json.dumps(d.get("extra") or {}, ensure_ascii=False),
            }
        )
    return buf.getvalue()


def export_request_logs(
    store: MemoryRequestLogStore,
    *,
    fmt: str = "json",
    request_id: str | None = None,
    tenant_id: str | None = None,
    path_prefix: str | None = None,
    time_from: str | datetime | float | None = None,
    time_to: str | datetime | float | None = None,
    limit: int = 1000,
) -> tuple[str, list[RequestLogRecord]]:
    """按 request_id（等）检索并导出；不写源系统，旁路只读。"""
    if not request_id and not tenant_id and not path_prefix and not time_from:
        # 允许无过滤全量导出，但建议至少带 request_id
        pass
    rows = store.query(
        request_id=request_id,
        tenant_id=tenant_id,
        path_prefix=path_prefix,
        time_from=time_from,
        time_to=time_to,
        limit=limit,
    )
    fmt_l = (fmt or "json").lower()
    if fmt_l == "csv":
        body = records_to_csv(rows)
    elif fmt_l in {"ndjson", "jsonl"}:
        body = records_to_ndjson(rows)
    elif fmt_l == "json":
        body = records_to_json(rows)
    else:
        raise ValueError(f"unsupported export format: {fmt}")
    return body, rows


__all__ = [
    "REQUEST_LOG_EXPORT_ACTION",
    "RequestLogRecord",
    "MemoryRequestLogStore",
    "get_request_log_store",
    "reset_request_log_store",
    "records_to_json",
    "records_to_ndjson",
    "records_to_csv",
    "export_request_logs",
]
