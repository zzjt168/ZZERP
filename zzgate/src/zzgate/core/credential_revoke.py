"""API credential one-click revoke（交付运维 · 包 F）.

吊销后签名校验拒绝；进程内即时生效。分布式缓存刷新 SLA ≤
``REVOCATION_PROPAGATION_SECONDS``（60s）。无真实密钥。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from threading import Lock
from typing import Any

# 规范口径：吊销在 ≤60s 内对所有网关实例生效（本进程立即）
REVOCATION_PROPAGATION_SECONDS = 60

__all__ = [
    "REVOCATION_PROPAGATION_SECONDS",
    "CredentialRevocationStore",
    "RevocationRecord",
    "get_revocation_store",
    "reset_revocation_store",
    "set_revocation_store",
]


@dataclass(frozen=True)
class RevocationRecord:
    api_key: str
    revoked_at: float
    reason: str = ""
    actor: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "api_key": self.api_key,
            "revoked_at": self.revoked_at,
            "reason": self.reason,
            "actor": self.actor,
            "propagation_sla_seconds": REVOCATION_PROPAGATION_SECONDS,
        }


@dataclass
class CredentialRevocationStore:
    """In-process revocation set（单测 / 本机演示）。"""

    _records: dict[str, RevocationRecord] = field(default_factory=dict)
    _lock: Lock = field(default_factory=Lock)

    def revoke(
        self,
        api_key: str,
        *,
        reason: str = "",
        actor: str | None = None,
        at: float | None = None,
    ) -> RevocationRecord:
        key = (api_key or "").strip()
        if not key:
            raise ValueError("api_key must not be empty")
        record = RevocationRecord(
            api_key=key,
            revoked_at=float(at if at is not None else time.time()),
            reason=reason or "",
            actor=actor,
        )
        with self._lock:
            self._records[key] = record
        return record

    def is_revoked(self, api_key: str | None, *, now: float | None = None) -> bool:
        if not api_key:
            return False
        key = api_key.strip()
        with self._lock:
            record = self._records.get(key)
        if record is None:
            return False
        # 立即生效；now 参数便于单测固定时钟
        _ = now if now is not None else time.time()
        return True

    def get(self, api_key: str) -> RevocationRecord | None:
        with self._lock:
            return self._records.get(api_key.strip())

    def list_revoked(self) -> list[RevocationRecord]:
        with self._lock:
            return sorted(self._records.values(), key=lambda r: r.revoked_at, reverse=True)

    def clear(self) -> None:
        with self._lock:
            self._records.clear()


_STORE: CredentialRevocationStore | None = None


def get_revocation_store() -> CredentialRevocationStore:
    global _STORE
    if _STORE is None:
        _STORE = CredentialRevocationStore()
    return _STORE


def set_revocation_store(store: CredentialRevocationStore | None) -> None:
    global _STORE
    _STORE = store


def reset_revocation_store() -> CredentialRevocationStore:
    store = CredentialRevocationStore()
    set_revocation_store(store)
    return store
