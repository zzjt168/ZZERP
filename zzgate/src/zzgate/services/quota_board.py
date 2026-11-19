"""租户配额与限流看板（必做包 K）：QPS / 日调用 / 超限计数。"""

from __future__ import annotations

from typing import Any


def build_quota_board(
    *,
    tenant_id: str | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    # Lazy import：避免 services ↔ api 循环导入（export_openapi / webhook scripts）
    from zzgate.api.rate_limit import get_rate_limiter

    limiter = get_rate_limiter()
    if tenant_id:
        snap = limiter.snapshot(str(tenant_id), now=now).as_dict()
        return {
            "items": [snap],
            "count": 1,
            "tenant_id": str(tenant_id),
            "source": "in_process_rate_limiter",
            "readonly": True,
        }
    items = limiter.board(now=now)
    return {
        "items": items,
        "count": len(items),
        "tenant_id": None,
        "source": "in_process_rate_limiter",
        "readonly": True,
    }


__all__ = ["build_quota_board"]
