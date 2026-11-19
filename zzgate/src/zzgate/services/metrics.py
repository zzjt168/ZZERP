"""Prometheus 风格进程内指标（包 H）。

暴露：请求量、鉴权失败、同步延迟、死信数、熔断状态。
无真实密钥；刮取端点免鉴权（同 /health）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Callable

from zzgate.adapters.circuit_breaker import (
    STATE_PROM_VALUE,
    AdapterCircuitBreaker,
    get_circuit_breaker,
)

# 鉴权失败业务码（与 api/auth AuthError / ErrorCode 对齐）
AUTH_FAIL_CODES = frozenset(
    {
        1001,
        1002,
        1003,
        1004,
        1005,
        1006,
        1007,
        40100,
        40101,
        40102,
        40103,
        40104,
        40105,
    }
)


def _prom_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace('"', '\\"')
    )


def _label_str(labels: dict[str, str]) -> str:
    if not labels:
        return ""
    parts = [f'{k}="{_prom_escape(v)}"' for k, v in sorted(labels.items())]
    return "{" + ",".join(parts) + "}"


@dataclass
class MetricsRegistry:
    """进程内计数器 / 仪表；可注入死信与同步延迟提供者。"""

    _request_total: dict[tuple[str, str, str], int] = field(default_factory=dict)
    _auth_fail_total: int = 0
    _sync_lag_seconds: float = 0.0
    _dead_letter_open: int = 0
    _lock: Lock = field(default_factory=Lock, init=False, repr=False)
    dead_letter_provider: Callable[[], int] | None = None
    sync_lag_provider: Callable[[], float] | None = None
    circuit_provider: Callable[[], AdapterCircuitBreaker | None] | None = None

    def reset(self) -> None:
        with self._lock:
            self._request_total.clear()
            self._auth_fail_total = 0
            self._sync_lag_seconds = 0.0
            self._dead_letter_open = 0

    def observe_request(
        self,
        *,
        method: str,
        path: str,
        status_code: int,
        business_code: int | None = None,
    ) -> None:
        method_u = (method or "GET").upper()
        # 归一化：去掉 query；过长路径截断
        path_n = (path or "/").split("?", 1)[0][:120] or "/"
        status = str(int(status_code))
        with self._lock:
            key = (method_u, path_n, status)
            self._request_total[key] = self._request_total.get(key, 0) + 1
            if status_code in {401, 403} or (
                business_code is not None and int(business_code) in AUTH_FAIL_CODES
            ):
                self._auth_fail_total += 1

    def set_sync_lag_seconds(self, value: float) -> None:
        with self._lock:
            self._sync_lag_seconds = max(0.0, float(value))

    def set_dead_letter_open(self, value: int) -> None:
        with self._lock:
            self._dead_letter_open = max(0, int(value))

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            req = dict(self._request_total)
            auth_fail = self._auth_fail_total
            lag = self._sync_lag_seconds
            dlq = self._dead_letter_open
        if self.dead_letter_provider is not None:
            try:
                dlq = int(self.dead_letter_provider())
            except Exception:  # noqa: BLE001
                pass
        if self.sync_lag_provider is not None:
            try:
                lag = float(self.sync_lag_provider())
            except Exception:  # noqa: BLE001
                pass
        breaker = None
        if self.circuit_provider is not None:
            try:
                breaker = self.circuit_provider()
            except Exception:  # noqa: BLE001
                breaker = None
        if breaker is None:
            breaker = get_circuit_breaker("gjp", create=True)
        assert breaker is not None
        return {
            "request_total": [
                {
                    "method": m,
                    "path": p,
                    "status": s,
                    "value": v,
                }
                for (m, p, s), v in sorted(req.items())
            ],
            "auth_fail_total": auth_fail,
            "sync_lag_seconds": lag,
            "dead_letter_open": dlq,
            "circuit_breaker": breaker.as_dict(),
        }

    def render_prometheus(self) -> str:
        snap = self.snapshot()
        lines: list[str] = [
            "# HELP zzgate_requests_total Total HTTP requests observed by the gateway.",
            "# TYPE zzgate_requests_total counter",
        ]
        for row in snap["request_total"]:
            labels = _label_str(
                {
                    "method": row["method"],
                    "path": row["path"],
                    "status": row["status"],
                }
            )
            lines.append(f"zzgate_requests_total{labels} {int(row['value'])}")

        lines.extend(
            [
                "# HELP zzgate_auth_fail_total Authentication / authorization failures.",
                "# TYPE zzgate_auth_fail_total counter",
                f"zzgate_auth_fail_total {int(snap['auth_fail_total'])}",
                "# HELP zzgate_sync_lag_seconds Seconds since last successful sync watermark.",
                "# TYPE zzgate_sync_lag_seconds gauge",
                f"zzgate_sync_lag_seconds {float(snap['sync_lag_seconds']):.3f}",
                "# HELP zzgate_dead_letter_open Open sync dead-letter rows.",
                "# TYPE zzgate_dead_letter_open gauge",
                f"zzgate_dead_letter_open {int(snap['dead_letter_open'])}",
            ]
        )
        cb = snap["circuit_breaker"]
        state_name = str(cb.get("state") or "closed")
        state_val = int(cb.get("prometheus_state", STATE_PROM_VALUE.get(state_name, 0)))
        lines.extend(
            [
                "# HELP zzgate_circuit_breaker_state Adapter circuit breaker state "
                "(0=closed 1=half_open 2=open).",
                "# TYPE zzgate_circuit_breaker_state gauge",
                f'zzgate_circuit_breaker_state{{name="{_prom_escape(str(cb.get("name") or "gjp"))}",'
                f'state="{_prom_escape(state_name)}"}} {state_val}',
                "# HELP zzgate_circuit_breaker_failures Consecutive adapter failures.",
                "# TYPE zzgate_circuit_breaker_failures gauge",
                f'zzgate_circuit_breaker_failures{{name="{_prom_escape(str(cb.get("name") or "gjp"))}"}} '
                f'{int(cb.get("consecutive_failures") or 0)}',
            ]
        )
        return "\n".join(lines) + "\n"


_REGISTRY: MetricsRegistry | None = None
_REG_LOCK = Lock()


def get_metrics_registry() -> MetricsRegistry:
    global _REGISTRY
    with _REG_LOCK:
        if _REGISTRY is None:
            _REGISTRY = MetricsRegistry()
        return _REGISTRY


def reset_metrics_registry() -> MetricsRegistry:
    global _REGISTRY
    with _REG_LOCK:
        _REGISTRY = MetricsRegistry()
        return _REGISTRY


def bind_ops_providers(
    registry: MetricsRegistry | None = None,
    *,
    tenant_id: str | None = None,
) -> MetricsRegistry:
    """把 OpsRuntime 死信数 / 同步延迟 / 熔断接到指标注册表。"""
    from zzgate.api.deps import get_ops_runtime
    from zzgate.core.config import DEMO_TENANT_ID

    reg = registry or get_metrics_registry()
    tid = tenant_id or DEMO_TENANT_ID

    def _dlq() -> int:
        rt = get_ops_runtime()
        return sum(1 for i in rt.dead_letters.items if i.status == "open")

    def _lag() -> float:
        rt = get_ops_runtime()
        latest = rt.sync_log.latest(tid)
        if latest is None or latest.finished_at is None:
            # 回落：看板同源逻辑可注入；此处用 0 表示未知/无同步
            return float(reg._sync_lag_seconds)  # noqa: SLF001 — 保留手动 set 值
        from datetime import datetime, timezone

        finished = latest.finished_at
        if finished.tzinfo is None:
            finished = finished.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        return max(0.0, (now - finished).total_seconds())

    def _breaker() -> AdapterCircuitBreaker | None:
        return get_circuit_breaker("gjp", create=True)

    reg.dead_letter_provider = _dlq
    reg.sync_lag_provider = _lag
    reg.circuit_provider = _breaker
    return reg


__all__ = [
    "AUTH_FAIL_CODES",
    "MetricsRegistry",
    "bind_ops_providers",
    "get_metrics_registry",
    "reset_metrics_registry",
]
