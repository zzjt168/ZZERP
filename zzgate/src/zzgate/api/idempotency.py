"""Idempotency-Key skeleton for write APIs (tech doc §6).

Full replay cache for all 12 write endpoints is TODO (Sprint 3 follow-up).
This module provides the in-memory store + helper used by gateway middleware.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from threading import Lock
from typing import Any

IDEMPOTENCY_HEADER = "Idempotency-Key"
DEFAULT_TTL_SECONDS = 24 * 3600


@dataclass
class IdempotencyRecord:
    status_code: int
    body: dict[str, Any]
    created_at: float


class IdempotencyStore:
    """Process-local Idempotency-Key → cached response."""

    def __init__(self, *, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> None:
        self.ttl_seconds = ttl_seconds
        self._items: dict[str, IdempotencyRecord] = {}
        self._lock = Lock()

    def _key(self, tenant_id: str, idem_key: str) -> str:
        return f"{tenant_id}:{idem_key.strip()}"

    def get(self, tenant_id: str, idem_key: str, *, now: float | None = None) -> IdempotencyRecord | None:
        if not idem_key or not idem_key.strip():
            return None
        now = time.time() if now is None else now
        with self._lock:
            rec = self._items.get(self._key(tenant_id, idem_key))
            if rec is None:
                return None
            if now - rec.created_at > self.ttl_seconds:
                self._items.pop(self._key(tenant_id, idem_key), None)
                return None
            return rec

    def put(
        self,
        tenant_id: str,
        idem_key: str,
        *,
        status_code: int,
        body: dict[str, Any],
        now: float | None = None,
    ) -> None:
        if not idem_key or not idem_key.strip():
            return
        now = time.time() if now is None else now
        with self._lock:
            self._items[self._key(tenant_id, idem_key)] = IdempotencyRecord(
                status_code=status_code,
                body=body,
                created_at=now,
            )

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


# TODO(Sprint 3+): persist Idempotency-Key in Redis/PG; cover POST orders/payments/webhooks.
