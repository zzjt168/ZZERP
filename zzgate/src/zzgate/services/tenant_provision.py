"""租户一键开通（必做包 G）：建租户、加密凭证槽、发 API Key、钩 M0 自检。

进程内内存实现，供 CLI / API / 单测。无真实密钥；主密钥仅环境变量 ZZ_MASTER_KEY。
旁路只读不写客户原 ERP。
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any
from uuid import UUID

from zzgate.core.crypto import SecretBox
from zzgate.core.demo_credentials import DemoCredential
from zzgate.services.m0_checklist import M0ChecklistReport, build_m0_checklist_report

__all__ = [
    "ProvisionedTenant",
    "ProvisionResult",
    "TenantProvisionStore",
    "get_provision_store",
    "lookup_provisioned_credential",
    "provision_tenant",
    "reset_provision_store",
    "set_provision_store",
]

_ADAPTER_TYPES = frozenset({"gjp", "zz_native", "csv"})


@dataclass
class ProvisionedTenant:
    tenant_id: str
    tenant_code: str
    name: str
    adapter_type: str
    status: str
    api_key: str
    # ciphertext only — never persist plaintext secrets
    api_key_ciphertext: bytes
    hmac_ciphertext: bytes
    db_dsn_ciphertext: bytes | None
    key_version: int
    created_at: str
    meta: dict[str, Any] = field(default_factory=dict)

    def as_public_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "tenant_code": self.tenant_code,
            "name": self.name,
            "adapter_type": self.adapter_type,
            "status": self.status,
            "api_key": self.api_key,
            "key_version": self.key_version,
            "created_at": self.created_at,
            "has_encrypted_slots": {
                "api_key": True,
                "hmac": True,
                "db_dsn": self.db_dsn_ciphertext is not None,
            },
            "meta": dict(self.meta),
        }


@dataclass
class ProvisionResult:
    tenant: ProvisionedTenant
    api_secret: str
    m0_checklist: M0ChecklistReport
    note: str = (
        "api_secret shown once; ciphertext stored in encrypted slot; "
        "no plaintext on disk; bypass read-only"
    )

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant": self.tenant.as_public_dict(),
            "api_key": self.tenant.api_key,
            "api_secret": self.api_secret,
            "m0_checklist": self.m0_checklist.as_dict(),
            "note": self.note,
        }


@dataclass
class TenantProvisionStore:
    """In-process tenant + encrypted credential slots（演示 / 单测）。"""

    _by_code: dict[str, ProvisionedTenant] = field(default_factory=dict)
    _by_id: dict[str, ProvisionedTenant] = field(default_factory=dict)
    _by_api_key: dict[str, ProvisionedTenant] = field(default_factory=dict)
    # plaintext secrets kept only in-process for HMAC verify (never written to disk)
    _secrets: dict[str, str] = field(default_factory=dict)
    _lock: Lock = field(default_factory=Lock)

    def get_by_code(self, tenant_code: str) -> ProvisionedTenant | None:
        with self._lock:
            return self._by_code.get(tenant_code.strip())

    def get_by_api_key(self, api_key: str) -> ProvisionedTenant | None:
        with self._lock:
            return self._by_api_key.get((api_key or "").strip())

    def get_secret(self, api_key: str) -> str | None:
        with self._lock:
            return self._secrets.get((api_key or "").strip())

    def list_tenants(self) -> list[ProvisionedTenant]:
        with self._lock:
            return list(self._by_code.values())

    def put(
        self,
        tenant: ProvisionedTenant,
        *,
        api_secret: str,
    ) -> None:
        with self._lock:
            if tenant.tenant_code in self._by_code:
                raise ValueError(f"tenant_code already exists: {tenant.tenant_code}")
            if tenant.api_key in self._by_api_key:
                raise ValueError("api_key collision")
            self._by_code[tenant.tenant_code] = tenant
            self._by_id[tenant.tenant_id] = tenant
            self._by_api_key[tenant.api_key] = tenant
            self._secrets[tenant.api_key] = api_secret

    def clear(self) -> None:
        with self._lock:
            self._by_code.clear()
            self._by_id.clear()
            self._by_api_key.clear()
            self._secrets.clear()


_STORE: TenantProvisionStore | None = None


def get_provision_store() -> TenantProvisionStore:
    global _STORE
    if _STORE is None:
        _STORE = TenantProvisionStore()
    return _STORE


def set_provision_store(store: TenantProvisionStore | None) -> None:
    global _STORE
    _STORE = store


def reset_provision_store() -> TenantProvisionStore:
    store = TenantProvisionStore()
    set_provision_store(store)
    return store


def lookup_provisioned_credential(api_key: str | None) -> DemoCredential | None:
    """Resolve provisioned Api-Key to DemoCredential-shaped principal."""
    if not api_key:
        return None
    store = get_provision_store()
    tenant = store.get_by_api_key(api_key)
    secret = store.get_secret(api_key)
    if tenant is None or secret is None:
        return None
    return DemoCredential(
        api_key=tenant.api_key,
        api_secret=secret,
        tenant_id=UUID(tenant.tenant_id),
        tenant_code=tenant.tenant_code,
    )


def _issue_api_pair() -> tuple[str, str]:
    """Placeholder keys only — prefix marks them non-production."""
    api_key = f"zzg_demo_{secrets.token_urlsafe(16)}"
    api_secret = f"zzg_hmac_{secrets.token_urlsafe(24)}"
    return api_key, api_secret


def provision_tenant(
    *,
    tenant_code: str,
    name: str,
    adapter_type: str = "gjp",
    tz_name: str = "Asia/Shanghai",
    master_key: str | None = None,
    db_dsn_placeholder: str | None = None,
    m0_checked_ids: list[str] | None = None,
    store: TenantProvisionStore | None = None,
    tenant_id: str | None = None,
) -> ProvisionResult:
    """一键开通：建租户 + 加密凭证槽 + 发 Key + 挂 M0 自检报告。"""
    code = (tenant_code or "").strip()
    if not code:
        raise ValueError("tenant_code is required")
    display = (name or "").strip() or code
    adapter = (adapter_type or "gjp").strip().lower()
    if adapter not in _ADAPTER_TYPES:
        raise ValueError(f"adapter_type must be one of {sorted(_ADAPTER_TYPES)}")

    box = SecretBox(master_key=master_key)
    api_key, api_secret = _issue_api_pair()
    tid = tenant_id or str(uuid.uuid4())
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    api_key_ct = box.encrypt(api_key)
    hmac_ct = box.encrypt(api_secret)
    dsn_ct: bytes | None = None
    if db_dsn_placeholder is not None:
        # Slot exists; empty string allowed (no real DSN). Never log plaintext.
        dsn_ct = box.encrypt(db_dsn_placeholder)

    tenant = ProvisionedTenant(
        tenant_id=tid,
        tenant_code=code,
        name=display,
        adapter_type=adapter,
        status="active",
        api_key=api_key,
        api_key_ciphertext=api_key_ct,
        hmac_ciphertext=hmac_ct,
        db_dsn_ciphertext=dsn_ct,
        key_version=1,
        created_at=now,
        meta={"timezone": tz_name, "provisioned_by": "zzgate.tenant_provision"},
    )

    target = store or get_provision_store()
    target.put(tenant, api_secret=api_secret)

    m0 = build_m0_checklist_report(
        tenant_code=code,
        checked_ids=m0_checked_ids or [],
        notes={
            "m0-01": "provisioned via one-click; confirm ERP version on-site",
            "m0-02": "bypass read-only confirmed at provision",
        },
    )
    return ProvisionResult(tenant=tenant, api_secret=api_secret, m0_checklist=m0)
