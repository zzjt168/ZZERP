"""Adapters package — lazy-export heavy SQL adapter to avoid import cycles."""

from __future__ import annotations

from typing import Any

from zzgate.adapters.base import (
    AdapterError,
    BaseAdapter,
    ForbiddenWriteError,
    assert_readonly_sql,
)
from zzgate.adapters.circuit_breaker import (
    AdapterCircuitBreaker,
    CircuitGuardedAdapter,
    CircuitOpenError,
    CircuitState,
    get_circuit_breaker,
    make_sync_failed_hook,
    reset_circuit_breakers,
)
from zzgate.adapters.csv_adapter import CsvAdapter
from zzgate.adapters.mapping import (
    MappingConfig,
    MappingValidationError,
    load_mapping_file,
)

# GjpProbe: import from zzgate.adapters.gjp_probe (avoid -m runpy warning)
# GjpSqlServerAdapter: lazy — daily_sync ↔ gjp_sqlserver cycle via services.__init__

__all__ = [
    "AdapterError",
    "AdapterCircuitBreaker",
    "BaseAdapter",
    "CircuitGuardedAdapter",
    "CircuitOpenError",
    "CircuitState",
    "ForbiddenWriteError",
    "assert_readonly_sql",
    "CsvAdapter",
    "GjpSqlServerAdapter",
    "MappingConfig",
    "MappingValidationError",
    "get_circuit_breaker",
    "load_mapping_file",
    "make_sync_failed_hook",
    "reset_circuit_breakers",
]


def __getattr__(name: str) -> Any:
    if name == "GjpSqlServerAdapter":
        from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter

        return GjpSqlServerAdapter
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
