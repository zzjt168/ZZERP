"""API 弃用头与兼容窗口（必做包 O）：Deprecation / Sunset / Link。

RFC 8594（Deprecation）+ RFC 8594 Sunset 惯例：
- ``Deprecation``：弃用生效时刻（HTTP-date）或 ``true``
- ``Sunset``：计划下线时刻（HTTP-date）
- ``Link``：``rel="successor-version"`` 指向替代路径

兼容窗口默认 90 天（可被档案 ``api.deprecation_compat_days`` 覆盖）。
旁路只读；无真实密钥。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from typing import Any, Iterable

__all__ = [
    "DEFAULT_COMPAT_DAYS",
    "DeprecationEntry",
    "DEPRECATION_REGISTRY",
    "find_deprecation",
    "deprecation_headers",
    "registry_as_list",
]

DEFAULT_COMPAT_DAYS = 90

# 固定演示弃用项（包 O）：旧健康别名 → /api/v1/health
# deprecation 日起算 compat_days 后 Sunset
_DEP_AT = datetime(2026, 11, 19, 0, 0, 0, tzinfo=timezone.utc)


@dataclass(frozen=True)
class DeprecationEntry:
    """单条弃用登记。"""

    path: str  # exact path match
    successor: str
    deprecated_at: datetime
    compat_days: int = DEFAULT_COMPAT_DAYS
    reason: str = ""

    @property
    def sunset_at(self) -> datetime:
        return self.deprecated_at + timedelta(days=self.compat_days)

    @property
    def in_compat_window(self) -> bool:
        now = datetime.now(timezone.utc)
        return now < self.sunset_at

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "successor": self.successor,
            "deprecated_at": self.deprecated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sunset_at": self.sunset_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "compat_days": self.compat_days,
            "in_compat_window": self.in_compat_window,
            "reason": self.reason,
        }


DEPRECATION_REGISTRY: tuple[DeprecationEntry, ...] = (
    DeprecationEntry(
        path="/api/v1/legacy/health",
        successor="/api/v1/health",
        deprecated_at=_DEP_AT,
        compat_days=DEFAULT_COMPAT_DAYS,
        # Header-safe ASCII；中文说明见 /meta/deprecations
        reason="legacy health alias; use /api/v1/health",
    ),
    DeprecationEntry(
        path="/api/v1/legacy/data-health",
        successor="/api/v1/data-health",
        deprecated_at=_DEP_AT,
        compat_days=DEFAULT_COMPAT_DAYS,
        reason="legacy data-health alias; use /api/v1/data-health",
    ),
)


def find_deprecation(path: str) -> DeprecationEntry | None:
    for entry in DEPRECATION_REGISTRY:
        if path == entry.path:
            return entry
    return None


def deprecation_headers(entry: DeprecationEntry) -> dict[str, str]:
    """生成响应头（Deprecation / Sunset / Link）。"""
    return {
        "Deprecation": format_datetime(entry.deprecated_at, usegmt=True),
        "Sunset": format_datetime(entry.sunset_at, usegmt=True),
        "Link": f'<{entry.successor}>; rel="successor-version"',
        "X-ZZGate-Compat-Days": str(entry.compat_days),
        "X-ZZGate-Deprecation-Reason": entry.reason or "deprecated",
    }


def registry_as_list(
    entries: Iterable[DeprecationEntry] | None = None,
) -> list[dict[str, Any]]:
    src = entries if entries is not None else DEPRECATION_REGISTRY
    return [e.as_dict() for e in src]
