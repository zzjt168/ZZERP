"""管家婆适配器熔断器（包 H）：连续失败开闸、半开探测、开闸告警钩子。

状态机：
  closed →（连续失败 ≥ threshold）→ open →（冷却到期）→ half_open
  half_open 探测成功 → closed；探测失败 → open

【必须】旁路只读；无真实密钥。开闸时触发 ``on_open``（通常投递 ``sync.failed``）。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from threading import Lock
from typing import Any, Callable, Generic, TypeVar

T = TypeVar("T")

DEFAULT_FAILURE_THRESHOLD = 5
DEFAULT_RECOVERY_TIMEOUT_SECONDS = 60.0
DEFAULT_HALF_OPEN_MAX_CALLS = 1

# Prometheus gauge 编码：0=closed 1=half_open 2=open
STATE_PROM_VALUE = {
    "closed": 0,
    "half_open": 1,
    "open": 2,
}


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(RuntimeError):
    """熔断开闸：拒绝调用源适配器。"""

    def __init__(self, name: str, *, opened_at: float | None = None, detail: str = "") -> None:
        self.name = name
        self.opened_at = opened_at
        self.detail = detail
        msg = f"circuit breaker open: {name}"
        if detail:
            msg = f"{msg} ({detail})"
        super().__init__(msg)


OnOpenHook = Callable[["AdapterCircuitBreaker", str], None]
"""(breaker, last_error) → None；用于投递 sync.failed 等告警。"""


@dataclass
class AdapterCircuitBreaker:
    """进程内熔断器；可包裹管家婆只读调用。"""

    name: str = "gjp"
    failure_threshold: int = DEFAULT_FAILURE_THRESHOLD
    recovery_timeout_seconds: float = DEFAULT_RECOVERY_TIMEOUT_SECONDS
    half_open_max_calls: int = DEFAULT_HALF_OPEN_MAX_CALLS
    on_open: OnOpenHook | None = None
    clock: Callable[[], float] = field(default=time.monotonic)
    _state: CircuitState = field(default=CircuitState.CLOSED, init=False)
    _consecutive_failures: int = field(default=0, init=False)
    _opened_at: float | None = field(default=None, init=False)
    _half_open_inflight: int = field(default=0, init=False)
    _half_open_successes: int = field(default=0, init=False)
    _last_error: str | None = field(default=None, init=False)
    _lock: Lock = field(default_factory=Lock, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if self.recovery_timeout_seconds < 0:
            raise ValueError("recovery_timeout_seconds must be >= 0")
        if self.half_open_max_calls < 1:
            raise ValueError("half_open_max_calls must be >= 1")

    @property
    def state(self) -> CircuitState:
        with self._lock:
            self._maybe_transition_to_half_open_unlocked()
            return self._state

    @property
    def consecutive_failures(self) -> int:
        with self._lock:
            return self._consecutive_failures

    @property
    def last_error(self) -> str | None:
        with self._lock:
            return self._last_error

    @property
    def opened_at(self) -> float | None:
        with self._lock:
            return self._opened_at

    def prometheus_state(self) -> int:
        return STATE_PROM_VALUE[self.state.value]

    def as_dict(self) -> dict[str, Any]:
        with self._lock:
            self._maybe_transition_to_half_open_unlocked()
            return {
                "name": self.name,
                "state": self._state.value,
                "consecutive_failures": self._consecutive_failures,
                "failure_threshold": self.failure_threshold,
                "recovery_timeout_seconds": self.recovery_timeout_seconds,
                "opened_at": self._opened_at,
                "last_error": self._last_error,
                "prometheus_state": STATE_PROM_VALUE[self._state.value],
            }

    def reset(self) -> None:
        with self._lock:
            self._state = CircuitState.CLOSED
            self._consecutive_failures = 0
            self._opened_at = None
            self._half_open_inflight = 0
            self._half_open_successes = 0
            self._last_error = None

    def allow(self) -> bool:
        """是否允许发起一次调用（半开时占用探测配额）。"""
        with self._lock:
            self._maybe_transition_to_half_open_unlocked()
            if self._state is CircuitState.CLOSED:
                return True
            if self._state is CircuitState.OPEN:
                return False
            # half_open
            if self._half_open_inflight >= self.half_open_max_calls:
                return False
            self._half_open_inflight += 1
            return True

    def record_success(self) -> None:
        with self._lock:
            if self._state is CircuitState.HALF_OPEN:
                self._half_open_inflight = max(0, self._half_open_inflight - 1)
                self._half_open_successes += 1
                # 一次成功探测即可关闸（默认 half_open_max_calls=1）
                self._state = CircuitState.CLOSED
                self._consecutive_failures = 0
                self._opened_at = None
                self._half_open_successes = 0
                self._last_error = None
                return
            self._consecutive_failures = 0
            self._last_error = None

    def record_failure(self, error: str | None = None) -> bool:
        """记录失败；若刚从 closed/half_open 切入 open，返回 True（应触发告警）。"""
        opened_now = False
        hook: OnOpenHook | None = None
        detail = ""
        with self._lock:
            if error:
                self._last_error = str(error)[:500]
            if self._state is CircuitState.HALF_OPEN:
                self._half_open_inflight = max(0, self._half_open_inflight - 1)
                self._open_unlocked(reason=self._last_error or "half_open probe failed")
                opened_now = True
                hook = self.on_open
                detail = self._last_error or ""
            else:
                self._consecutive_failures += 1
                if (
                    self._state is CircuitState.CLOSED
                    and self._consecutive_failures >= self.failure_threshold
                ):
                    self._open_unlocked(reason=self._last_error or "failure threshold")
                    opened_now = True
                    hook = self.on_open
                    detail = self._last_error or ""
        if opened_now and hook is not None:
            hook(self, detail)
        return opened_now

    def call(self, fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """受熔断保护地执行 fn；开闸时抛 CircuitOpenError。"""
        if not self.allow():
            raise CircuitOpenError(
                self.name,
                opened_at=self._opened_at,
                detail=self._last_error or "circuit open",
            )
        try:
            result = fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 — 业务失败计入熔断
            self.record_failure(str(exc))
            raise
        self.record_success()
        return result

    def _open_unlocked(self, *, reason: str) -> None:
        self._state = CircuitState.OPEN
        self._opened_at = self.clock()
        self._half_open_inflight = 0
        self._half_open_successes = 0
        if reason:
            self._last_error = reason[:500]

    def _maybe_transition_to_half_open_unlocked(self) -> None:
        if self._state is not CircuitState.OPEN:
            return
        if self._opened_at is None:
            return
        if (self.clock() - self._opened_at) >= self.recovery_timeout_seconds:
            self._state = CircuitState.HALF_OPEN
            self._half_open_inflight = 0
            self._half_open_successes = 0


@dataclass
class CircuitGuardedAdapter(Generic[T]):
    """把 BaseAdapter 调用包一层熔断（test_connection / fetch_*）。"""

    adapter: Any
    breaker: AdapterCircuitBreaker

    @property
    def adapter_type(self) -> str:
        return getattr(self.adapter, "adapter_type", "gjp")

    def close(self) -> None:
        close = getattr(self.adapter, "close", None)
        if callable(close):
            close()

    def test_connection(self) -> bool:
        return self.breaker.call(self.adapter.test_connection)

    def fetch_master(self, entity: str):
        return self.breaker.call(lambda: list(self.adapter.fetch_master(entity)))

    def fetch_docs(self, since=None):
        return self.breaker.call(lambda: list(self.adapter.fetch_docs(since=since)))

    def map_to_udm(self, entity: str, rows):
        # 映射/清洗本地执行，不经源库；不计入熔断
        return self.adapter.map_to_udm(entity, rows)


_DEFAULT_BREAKERS: dict[str, AdapterCircuitBreaker] = {}
_DEFAULT_LOCK = Lock()


def get_circuit_breaker(
    name: str = "gjp",
    *,
    failure_threshold: int = DEFAULT_FAILURE_THRESHOLD,
    recovery_timeout_seconds: float = DEFAULT_RECOVERY_TIMEOUT_SECONDS,
    create: bool = True,
) -> AdapterCircuitBreaker | None:
    with _DEFAULT_LOCK:
        existing = _DEFAULT_BREAKERS.get(name)
        if existing is not None:
            return existing
        if not create:
            return None
        br = AdapterCircuitBreaker(
            name=name,
            failure_threshold=failure_threshold,
            recovery_timeout_seconds=recovery_timeout_seconds,
        )
        _DEFAULT_BREAKERS[name] = br
        return br


def reset_circuit_breakers() -> None:
    with _DEFAULT_LOCK:
        for br in _DEFAULT_BREAKERS.values():
            br.reset()
        _DEFAULT_BREAKERS.clear()


def make_sync_failed_hook(
    *,
    tenant_id: str,
    webhooks: Any | None = None,
    alert_fn: Callable[[dict[str, Any]], None] | None = None,
) -> OnOpenHook:
    """构造开闸钩子：可选 Webhook ``sync.failed`` + 本地 alert_fn。"""

    def _hook(breaker: AdapterCircuitBreaker, last_error: str) -> None:
        payload = {
            "reason": "circuit_open",
            "adapter": breaker.name,
            "consecutive_failures": breaker.consecutive_failures,
            "failure_threshold": breaker.failure_threshold,
            "error": (last_error or "")[:500],
            "state": breaker.state.value,
        }
        if alert_fn is not None:
            alert_fn(payload)
        if webhooks is not None:
            webhooks.enqueue(
                tenant_id=tenant_id,
                event="sync.failed",
                payload=payload,
            )

    return _hook


__all__ = [
    "DEFAULT_FAILURE_THRESHOLD",
    "DEFAULT_HALF_OPEN_MAX_CALLS",
    "DEFAULT_RECOVERY_TIMEOUT_SECONDS",
    "STATE_PROM_VALUE",
    "AdapterCircuitBreaker",
    "CircuitGuardedAdapter",
    "CircuitOpenError",
    "CircuitState",
    "get_circuit_breaker",
    "make_sync_failed_hook",
    "reset_circuit_breakers",
]
