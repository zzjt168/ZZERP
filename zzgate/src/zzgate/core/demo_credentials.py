"""Placeholder demo API credentials for fixture / local runs.

NOT production secrets — never commit real keys.
Supports two fictional tenants for cross-tenant isolation tests,
plus a catalog-scoped readonly key（包 K）.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from uuid import UUID

from zzgate.core.scopes import ROLE_PRESETS, normalize_scopes, role_scopes

DEMO_API_KEY = "demo_api_key_not_real"
DEMO_API_SECRET = "demo_hmac_secret_not_real"
DEMO_TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")
DEMO_TENANT_CODE = "demo-tenant"

# 第二演示租户（跨租户越权用例；非真实密钥）
DEMO_API_KEY_B = "demo_api_key_b_not_real"
DEMO_API_SECRET_B = "demo_hmac_secret_b_not_real"
DEMO_TENANT_B_ID = UUID("00000000-0000-4000-8000-0000000000bf")
DEMO_TENANT_B_CODE = "demo-tenant-b"

# 只读角色 · catalog scopes（包 K；收窄为商品/库存/往来+meta）
DEMO_API_KEY_RO = "demo_api_key_readonly_not_real"
DEMO_API_SECRET_RO = "demo_hmac_secret_readonly_not_real"
DEMO_READONLY_ROLE = "catalog"


@dataclass(frozen=True)
class DemoCredential:
    api_key: str
    api_secret: str
    tenant_id: UUID
    tenant_code: str
    scopes: frozenset[str] = frozenset({"*"})
    role: str = "full"


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def resolve_demo_credentials() -> tuple[str, str, UUID]:
    """Primary demo tenant (backward compatible)."""
    key = _env("ZZ_DEMO_API_KEY", DEMO_API_KEY)
    secret = _env("ZZ_DEMO_API_SECRET", DEMO_API_SECRET)
    tid_raw = _env("ZZ_DEMO_TENANT_ID", str(DEMO_TENANT_ID))
    return key, secret, UUID(tid_raw)


def list_demo_credentials() -> list[DemoCredential]:
    """All known demo credentials (A + B + readonly); env overrides apply to A only."""
    key, secret, tid = resolve_demo_credentials()
    code = _env("ZZ_DEMO_TENANT_CODE", DEMO_TENANT_CODE) or DEMO_TENANT_CODE
    return [
        DemoCredential(
            api_key=key,
            api_secret=secret,
            tenant_id=tid,
            tenant_code=code,
            scopes=frozenset({"*"}),
            role="full",
        ),
        DemoCredential(
            api_key=_env("ZZ_DEMO_API_KEY_B", DEMO_API_KEY_B) or DEMO_API_KEY_B,
            api_secret=_env("ZZ_DEMO_API_SECRET_B", DEMO_API_SECRET_B)
            or DEMO_API_SECRET_B,
            tenant_id=UUID(
                _env("ZZ_DEMO_TENANT_B_ID", str(DEMO_TENANT_B_ID))
                or str(DEMO_TENANT_B_ID)
            ),
            tenant_code=_env("ZZ_DEMO_TENANT_B_CODE", DEMO_TENANT_B_CODE)
            or DEMO_TENANT_B_CODE,
            scopes=frozenset({"*"}),
            role="full",
        ),
        DemoCredential(
            api_key=_env("ZZ_DEMO_API_KEY_RO", DEMO_API_KEY_RO) or DEMO_API_KEY_RO,
            api_secret=_env("ZZ_DEMO_API_SECRET_RO", DEMO_API_SECRET_RO)
            or DEMO_API_SECRET_RO,
            tenant_id=tid,
            tenant_code=code,
            scopes=role_scopes(DEMO_READONLY_ROLE),
            role=DEMO_READONLY_ROLE,
        ),
    ]


def lookup_demo_credential(api_key: str | None) -> DemoCredential | None:
    if not api_key:
        return None
    for cred in list_demo_credentials():
        if cred.api_key == api_key:
            return cred
    return None


def scopes_for_role_name(role: str) -> frozenset[str]:
    if role not in ROLE_PRESETS:
        return normalize_scopes(["*"])
    return role_scopes(role)
