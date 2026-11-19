"""Adapter interface — 旁路只读，禁止写源 ERP。"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Iterable

# Forbidden SQL verbs against source ERP (defense-in-depth for SQL adapters)
_FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|EXEC|EXECUTE|TRUNCATE|DROP|ALTER|CREATE|GRANT|REVOKE)\b",
    re.IGNORECASE,
)


class AdapterError(RuntimeError):
    pass


class ForbiddenWriteError(AdapterError):
    """Raised when adapter code attempts a mutating statement against source."""


def assert_readonly_sql(sql: str) -> str:
    """Guard for SQL-based adapters: only SELECT (and WITH…SELECT) allowed."""
    stripped = sql.strip().rstrip(";")
    if _FORBIDDEN_SQL.search(stripped):
        raise ForbiddenWriteError(
            f"adapter must not run mutating SQL against source ERP: {sql[:120]!r}"
        )
    head = stripped.lstrip("(").lstrip().upper()
    if not (head.startswith("SELECT") or head.startswith("WITH")):
        raise ForbiddenWriteError(
            f"adapter SQL must be SELECT/WITH only, got: {sql[:120]!r}"
        )
    return sql


class BaseAdapter(ABC):
    """旁路只读：禁止对源 ERP 执行 INSERT/UPDATE/DELETE/EXEC。"""

    adapter_type: str = "base"

    @abstractmethod
    def test_connection(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def fetch_master(self, entity: str) -> Iterable[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def fetch_docs(self, since: datetime | None = None) -> Iterable[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def map_to_udm(
        self, entity: str, rows: Iterable[dict[str, Any]]
    ) -> Iterable[dict[str, Any]]:
        raise NotImplementedError
