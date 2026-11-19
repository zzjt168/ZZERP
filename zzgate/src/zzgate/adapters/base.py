"""Adapter interface skeleton (Sprint ZZ-5 will implement)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Iterable


class BaseAdapter(ABC):
    """旁路只读：禁止对源 ERP 执行 INSERT/UPDATE/DELETE/EXEC。"""

    @abstractmethod
    def test_connection(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def fetch_master(self, entity: str) -> Iterable[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def fetch_docs(self, since=None) -> Iterable[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def map_to_udm(self, rows: Iterable[dict[str, Any]]) -> Iterable[dict[str, Any]]:
        raise NotImplementedError
