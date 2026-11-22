"""API resource scopes · 只读角色收窄密钥能力（必做包 K）。

密钥绑定 scopes；鉴权通过后按路径要求的资源 scope 校验。
``*`` 表示全开；``ops:admin`` 隐含 ``ops:read``。无真实密钥。
"""

from __future__ import annotations

from typing import Iterable

# 资源级只读作用域（旁路只读 API）
READ_SCOPES: frozenset[str] = frozenset(
    {
        "products:read",
        "stock:read",
        "orders:read",
        "partners:read",
        "balance:read",
        "finance:read",
        "summary:read",
        "movements:read",
        "meta:read",
        "ops:read",
    }
)

WRITEISH_SCOPES: frozenset[str] = frozenset(
    {
        "ops:admin",  # 运维写操作（吊销/开通/轮换等）
    }
)

ALL_SCOPES: frozenset[str] = READ_SCOPES | WRITEISH_SCOPES | frozenset({"*"})

# 角色预设（只读角色 = 全部 *:read，不含 ops:admin）
ROLE_PRESETS: dict[str, frozenset[str]] = {
    "full": frozenset({"*"}),
    "readonly": frozenset(READ_SCOPES),
    "catalog": frozenset(
        {"products:read", "stock:read", "partners:read", "meta:read"}
    ),
    "finance": frozenset(
        {
            "orders:read",
            "balance:read",
            "finance:read",
            "summary:read",
            "meta:read",
        }
    ),
    "ops": frozenset({"ops:read", "ops:admin", "meta:read"}),
}

# 路径前缀 → 所需 scope（最长前缀优先；ops 写方法升为 ops:admin）
_PATH_SCOPE_PREFIXES: tuple[tuple[str, str], ...] = (
    ("/api/v1/products", "products:read"),
    ("/api/v1/stock", "stock:read"),
    ("/api/v1/orders", "orders:read"),
    ("/api/v1/partners", "partners:read"),
    ("/api/v1/balance", "balance:read"),
    ("/api/v1/ar", "balance:read"),
    ("/api/v1/ap", "balance:read"),
    ("/api/v1/finance", "finance:read"),
    ("/api/v1/purchase", "orders:read"),
    ("/api/v1/summary", "summary:read"),
    ("/api/v1/top-selling", "summary:read"),
    ("/api/v1/sales", "summary:read"),
    ("/api/v1/fulfillment", "orders:read"),
    ("/api/v1/factory", "orders:read"),
    ("/api/v1/mobile", "summary:read"),
    ("/api/v1/reports", "summary:read"),
    ("/api/v1/movements", "movements:read"),
    ("/api/v1/sale-preview", "orders:read"),
    ("/api/v1/meta", "meta:read"),
    ("/api/v1/delivery", "meta:read"),  # L1+L2 交付面（包 AJ）；POST demo 仍 meta:read
    ("/api/v1/data-health", "meta:read"),
    ("/api/v1/ops", "ops:read"),
    ("/api/v1/sync", "ops:read"),  # 复制覆盖率 / 抽样对拍（包 AB）；水位（包 AE）；健康日报/补跑（包 AH；POST → ops:admin）
    ("/api/v1/native", "ops:read"),  # 泽众自有录入（包 AE；POST → ops:admin）
    ("/api/v1/auth", "ops:read"),  # 监管账号元数据（包 AC；POST → ops:admin）
    ("/api/v1/ai", "summary:read"),  # AI 护栏 / NL 查数（包 AC）；找方向（包 AF/AH）；消灭问题（包 AG/AI）
)

SCOPE_DENIED_CODE = 1008

__all__ = [
    "ALL_SCOPES",
    "READ_SCOPES",
    "ROLE_PRESETS",
    "SCOPE_DENIED_CODE",
    "WRITEISH_SCOPES",
    "expand_scopes",
    "has_scope",
    "normalize_scopes",
    "required_scope_for_request",
    "role_scopes",
    "scopes_catalog",
]


def role_scopes(role: str) -> frozenset[str]:
    key = (role or "").strip().lower()
    if key not in ROLE_PRESETS:
        raise ValueError(f"unknown role: {role!r}; known={sorted(ROLE_PRESETS)}")
    return ROLE_PRESETS[key]


def normalize_scopes(scopes: Iterable[str] | None) -> frozenset[str]:
    if scopes is None:
        return frozenset({"*"})
    out: set[str] = set()
    for raw in scopes:
        s = (raw or "").strip()
        if not s:
            continue
        if s not in ALL_SCOPES and s != "*":
            raise ValueError(f"unknown scope: {s!r}")
        out.add(s)
    return frozenset(out) if out else frozenset({"*"})


def expand_scopes(scopes: Iterable[str] | None) -> frozenset[str]:
    """Expand ``*`` and ``ops:admin`` → ``ops:read`` for membership checks."""
    base = normalize_scopes(scopes)
    if "*" in base:
        return frozenset(ALL_SCOPES - {"*"}) | frozenset({"*"})
    out = set(base)
    if "ops:admin" in out:
        out.add("ops:read")
    return frozenset(out)


def has_scope(granted: Iterable[str] | None, required: str) -> bool:
    need = (required or "").strip()
    if not need:
        return True
    have = expand_scopes(granted)
    if "*" in have or "*" in normalize_scopes(granted):
        return True
    return need in have


def required_scope_for_request(method: str, path: str) -> str | None:
    """Return required scope for path, or None if no scope gate (public/health)."""
    p = (path or "").split("?", 1)[0]
    matched: str | None = None
    best_len = -1
    for prefix, scope in _PATH_SCOPE_PREFIXES:
        if p == prefix or p.startswith(prefix + "/") or p.startswith(prefix + "?"):
            if len(prefix) > best_len:
                best_len = len(prefix)
                matched = scope
    if matched is None:
        return None
    if matched == "ops:read" and (method or "GET").upper() not in {"GET", "HEAD", "OPTIONS"}:
        return "ops:admin"
    return matched


def scopes_catalog() -> dict:
    return {
        "scopes": sorted(ALL_SCOPES),
        "read_scopes": sorted(READ_SCOPES),
        "roles": {k: sorted(v) for k, v in sorted(ROLE_PRESETS.items())},
        "note": "旁路只读；无真实密钥；* = 全开",
    }
