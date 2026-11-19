"""密钥轮换双轨（必做包 K）：新旧 Key 并存窗口 + 到期提示。

流程：
1. ``start_rotation(old_api_key)`` → 发新 Key，进入 dual_track，旧 Key 仍可用
2. 窗口内新旧并存；``tip`` / ``tip_level`` 提示剩余时间
3. ``complete_rotation`` 或 ``grace_until`` 到期 → 旧 Key 退役，仅新 Key 有效

进程内演示；占位密钥前缀 ``zzg_demo_`` / ``zzg_hmac_``；无真实密钥。
"""

from __future__ import annotations

import secrets
import time
import uuid
from dataclasses import dataclass, field
from threading import Lock
from typing import Any
from uuid import UUID

from zzgate.core.demo_credentials import DemoCredential
from zzgate.core.scopes import normalize_scopes

DEFAULT_GRACE_HOURS = 48
TIP_WARNING_HOURS = 6
TIP_CRITICAL_HOURS = 1

__all__ = [
    "DEFAULT_GRACE_HOURS",
    "KeyRotationStore",
    "RotationWindow",
    "get_rotation_store",
    "lookup_rotation_credential",
    "reset_rotation_store",
    "set_rotation_store",
]


def _issue_pair() -> tuple[str, str]:
    return (
        f"zzg_demo_{secrets.token_urlsafe(16)}",
        f"zzg_hmac_{secrets.token_urlsafe(24)}",
    )


@dataclass(frozen=True)
class RotationWindow:
    rotation_id: str
    tenant_id: UUID
    tenant_code: str
    old_api_key: str
    new_api_key: str
    started_at: float
    grace_until: float
    scopes: frozenset[str]
    status: str  # dual_track | completed | expired
    completed_at: float | None = None

    def tip_payload(self, *, now: float | None = None) -> dict[str, Any]:
        now = time.time() if now is None else now
        remaining = self.grace_until - now
        if self.status == "completed":
            tip_level = "completed"
            tip = "轮换已完成；旧 Key 已退役，请只用新 Key"
        elif remaining <= 0 or self.status == "expired":
            tip_level = "expired"
            tip = "并存窗口已到期；旧 Key 已失效，请改用新 Key"
        elif remaining <= TIP_CRITICAL_HOURS * 3600:
            tip_level = "critical"
            mins = max(1, int(remaining // 60))
            tip = f"并存窗口将在约 {mins} 分钟后结束，请立即切换到新 Key"
        elif remaining <= TIP_WARNING_HOURS * 3600:
            tip_level = "warning"
            hours = max(1, int(remaining // 3600))
            tip = f"新旧 Key 并存窗口将在约 {hours} 小时后结束，请尽快切换"
        else:
            tip_level = "info"
            hours = int(remaining // 3600)
            tip = f"双轨并存中；约 {hours} 小时后旧 Key 失效"
        return {
            "rotation_id": self.rotation_id,
            "tenant_id": str(self.tenant_id),
            "tenant_code": self.tenant_code,
            "old_api_key": self.old_api_key,
            "new_api_key": self.new_api_key,
            "started_at": self.started_at,
            "grace_until": self.grace_until,
            "grace_until_iso": time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.grace_until)
            ),
            "status": (
                "expired"
                if remaining <= 0 and self.status == "dual_track"
                else self.status
            ),
            "scopes": sorted(self.scopes),
            "expires_in_seconds": max(0, int(remaining)),
            "tip": tip,
            "tip_level": tip_level,
            "completed_at": self.completed_at,
        }


@dataclass
class KeyRotationStore:
    """In-process dual-track key rotation."""

    _windows: dict[str, RotationWindow] = field(default_factory=dict)
    _secrets: dict[str, str] = field(default_factory=dict)  # new_api_key → secret
    _creds: dict[str, DemoCredential] = field(default_factory=dict)  # active new keys
    _retired_old: dict[str, str] = field(default_factory=dict)  # old_key → rotation_id
    _lock: Lock = field(default_factory=Lock)

    def start(
        self,
        *,
        old_api_key: str,
        tenant_id: UUID,
        tenant_code: str,
        scopes: frozenset[str] | None = None,
        grace_hours: float = DEFAULT_GRACE_HOURS,
        now: float | None = None,
        new_api_key: str | None = None,
        new_api_secret: str | None = None,
    ) -> tuple[RotationWindow, str]:
        """Start dual-track rotation. Returns (window, new_api_secret once)."""
        old = (old_api_key or "").strip()
        if not old:
            raise ValueError("old_api_key must not be empty")
        now = time.time() if now is None else now
        grace = max(0.01, float(grace_hours))
        if new_api_key and new_api_secret:
            nk, ns = new_api_key.strip(), new_api_secret.strip()
        else:
            nk, ns = _issue_pair()
        scoped = normalize_scopes(scopes)
        rid = f"rot_{uuid.uuid4().hex[:16]}"
        window = RotationWindow(
            rotation_id=rid,
            tenant_id=tenant_id,
            tenant_code=tenant_code,
            old_api_key=old,
            new_api_key=nk,
            started_at=now,
            grace_until=now + grace * 3600,
            scopes=scoped,
            status="dual_track",
        )
        cred = DemoCredential(
            api_key=nk,
            api_secret=ns,
            tenant_id=tenant_id,
            tenant_code=tenant_code,
            scopes=scoped,
            role="rotated",
        )
        with self._lock:
            # one active dual_track per old key
            for w in self._windows.values():
                if w.old_api_key == old and w.status == "dual_track":
                    raise ValueError("rotation already in progress for this Api-Key")
            self._windows[rid] = window
            self._secrets[nk] = ns
            self._creds[nk] = cred
        return window, ns

    def _refresh_expired(self, *, now: float) -> None:
        updates: list[tuple[str, RotationWindow]] = []
        for rid, w in self._windows.items():
            if w.status == "dual_track" and now >= w.grace_until:
                updates.append(
                    (
                        rid,
                        RotationWindow(
                            rotation_id=w.rotation_id,
                            tenant_id=w.tenant_id,
                            tenant_code=w.tenant_code,
                            old_api_key=w.old_api_key,
                            new_api_key=w.new_api_key,
                            started_at=w.started_at,
                            grace_until=w.grace_until,
                            scopes=w.scopes,
                            status="expired",
                            completed_at=w.grace_until,
                        ),
                    )
                )
        for rid, w in updates:
            self._windows[rid] = w
            self._retired_old[w.old_api_key] = rid

    def complete(
        self,
        rotation_id: str,
        *,
        now: float | None = None,
    ) -> RotationWindow:
        now = time.time() if now is None else now
        with self._lock:
            self._refresh_expired(now=now)
            w = self._windows.get(rotation_id)
            if w is None:
                raise KeyError(f"unknown rotation_id: {rotation_id}")
            if w.status == "completed":
                return w
            done = RotationWindow(
                rotation_id=w.rotation_id,
                tenant_id=w.tenant_id,
                tenant_code=w.tenant_code,
                old_api_key=w.old_api_key,
                new_api_key=w.new_api_key,
                started_at=w.started_at,
                grace_until=w.grace_until,
                scopes=w.scopes,
                status="completed",
                completed_at=now,
            )
            self._windows[rotation_id] = done
            self._retired_old[w.old_api_key] = rotation_id
            return done

    def is_retired(self, api_key: str | None, *, now: float | None = None) -> bool:
        if not api_key:
            return False
        key = api_key.strip()
        now = time.time() if now is None else now
        with self._lock:
            self._refresh_expired(now=now)
            if key in self._retired_old:
                return True
            # dual_track still valid for old key
            return False

    def lookup(self, api_key: str | None) -> DemoCredential | None:
        if not api_key:
            return None
        key = api_key.strip()
        with self._lock:
            return self._creds.get(key)

    def get_secret(self, api_key: str | None) -> str | None:
        if not api_key:
            return None
        with self._lock:
            return self._secrets.get(api_key.strip())

    def list_windows(self, *, now: float | None = None) -> list[dict[str, Any]]:
        now = time.time() if now is None else now
        with self._lock:
            self._refresh_expired(now=now)
            rows = [w.tip_payload(now=now) for w in self._windows.values()]
        rows.sort(key=lambda r: r["started_at"], reverse=True)
        return rows

    def get(self, rotation_id: str, *, now: float | None = None) -> dict[str, Any] | None:
        now = time.time() if now is None else now
        with self._lock:
            self._refresh_expired(now=now)
            w = self._windows.get(rotation_id)
            return None if w is None else w.tip_payload(now=now)

    def clear(self) -> None:
        with self._lock:
            self._windows.clear()
            self._secrets.clear()
            self._creds.clear()
            self._retired_old.clear()


_STORE: KeyRotationStore | None = None


def get_rotation_store() -> KeyRotationStore:
    global _STORE
    if _STORE is None:
        _STORE = KeyRotationStore()
    return _STORE


def set_rotation_store(store: KeyRotationStore | None) -> None:
    global _STORE
    _STORE = store


def reset_rotation_store() -> KeyRotationStore:
    store = KeyRotationStore()
    set_rotation_store(store)
    return store


def lookup_rotation_credential(api_key: str | None) -> DemoCredential | None:
    return get_rotation_store().lookup(api_key)
