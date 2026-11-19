"""告警静默窗口（必做包 R）：维护期抑制 webhook。

进程内可测；旁路只读源 ERP；无真实密钥。
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any

__all__ = [
    "SilenceWindow",
    "MemorySilenceStore",
    "get_silence_store",
    "reset_silence_store",
    "set_silence_store",
    "parse_iso_utc",
    "utc_now",
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso_utc(value: str) -> datetime:
    text = (value or "").strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class SilenceWindow:
    window_id: str
    starts_at: datetime
    ends_at: datetime
    reason: str = "maintenance"
    tenant_id: str | None = None  # None = 全局
    created_at: datetime = field(default_factory=utc_now)
    active: bool = True

    def contains(self, when: datetime, *, tenant_id: str | None = None) -> bool:
        if not self.active:
            return False
        if self.tenant_id is not None and tenant_id is not None:
            if self.tenant_id != tenant_id:
                return False
        # 全局窗口对任意租户生效；租户窗口仅匹配该租户
        if self.tenant_id is not None and tenant_id is None:
            # 查询未指定租户时，租户窗口仍算「存在」；投递时会带 tenant_id
            pass
        w = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
        w = w.astimezone(timezone.utc)
        return self.starts_at <= w < self.ends_at

    def as_dict(self) -> dict[str, Any]:
        return {
            "window_id": self.window_id,
            "starts_at": _iso(self.starts_at),
            "ends_at": _iso(self.ends_at),
            "reason": self.reason,
            "tenant_id": self.tenant_id,
            "created_at": _iso(self.created_at),
            "active": self.active,
        }


@dataclass
class MemorySilenceStore:
    windows: list[SilenceWindow] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def add(
        self,
        *,
        starts_at: datetime | str,
        ends_at: datetime | str,
        reason: str = "maintenance",
        tenant_id: str | None = None,
        window_id: str | None = None,
    ) -> SilenceWindow:
        start = parse_iso_utc(starts_at) if isinstance(starts_at, str) else starts_at
        end = parse_iso_utc(ends_at) if isinstance(ends_at, str) else ends_at
        if end <= start:
            raise ValueError("ends_at must be after starts_at")
        win = SilenceWindow(
            window_id=window_id or f"sil_{uuid.uuid4().hex[:12]}",
            starts_at=start.astimezone(timezone.utc),
            ends_at=end.astimezone(timezone.utc),
            reason=reason or "maintenance",
            tenant_id=tenant_id or None,
        )
        with self._lock:
            self.windows.append(win)
        return win

    def list_windows(
        self,
        *,
        tenant_id: str | None = None,
        include_inactive: bool = False,
        when: datetime | None = None,
    ) -> list[SilenceWindow]:
        with self._lock:
            items = list(self.windows)
        if not include_inactive:
            items = [w for w in items if w.active]
        if tenant_id is not None:
            items = [
                w
                for w in items
                if w.tenant_id is None or w.tenant_id == tenant_id
            ]
        if when is not None:
            items = [w for w in items if w.contains(when, tenant_id=tenant_id)]
        return items

    def clear(self, window_id: str) -> SilenceWindow | None:
        with self._lock:
            for w in self.windows:
                if w.window_id == window_id:
                    w.active = False
                    return w
        return None

    def clear_all(self) -> int:
        n = 0
        with self._lock:
            for w in self.windows:
                if w.active:
                    w.active = False
                    n += 1
        return n

    def is_silenced(
        self,
        *,
        tenant_id: str | None = None,
        when: datetime | None = None,
    ) -> SilenceWindow | None:
        now = when or utc_now()
        matches = self.list_windows(tenant_id=tenant_id, when=now)
        # 优先租户专属，其次全局
        tenant_hits = [w for w in matches if w.tenant_id == tenant_id]
        if tenant_hits:
            return tenant_hits[0]
        global_hits = [w for w in matches if w.tenant_id is None]
        return global_hits[0] if global_hits else None

    def as_dict(self) -> dict[str, Any]:
        return {
            "windows": [w.as_dict() for w in self.list_windows(include_inactive=True)],
            "active_count": len(self.list_windows()),
        }


_STORE: MemorySilenceStore | None = None


def get_silence_store() -> MemorySilenceStore:
    global _STORE
    if _STORE is None:
        _STORE = MemorySilenceStore()
    return _STORE


def set_silence_store(store: MemorySilenceStore | None) -> None:
    global _STORE
    _STORE = store


def reset_silence_store() -> MemorySilenceStore:
    store = MemorySilenceStore()
    set_silence_store(store)
    return store


def store_to_json(store: MemorySilenceStore) -> str:
    return json.dumps(store.as_dict(), ensure_ascii=False, indent=2)
