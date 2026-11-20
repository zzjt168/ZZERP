"""监管角色账号模型（必做包 AC · 能力 4）。

泽众侧只读监管账号元数据：只监管指导、不录入原 ERP。
写操作仅落泽众侧内存元数据；禁止 ERP 录入写路径。
无真实密钥；旁路只读源 ERP。
"""

from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Iterable

# 监管角色套装（只读；不增加 ERP 录入席）
SUPERVISE_ROLES: frozenset[str] = frozenset({"boss", "ops", "warehouse", "readonly"})

# 明确禁止的「录入 / 写原 ERP」路径与动作（演示护栏清单）
FORBIDDEN_ERP_WRITE_PATHS: tuple[str, ...] = (
    "erp.doc.create",
    "erp.doc.update",
    "erp.doc.delete",
    "erp.stock.adjust",
    "erp.payment.create",
    "erp.partner.write",
    "erp.sql.write",
    "source_db.insert",
    "source_db.update",
    "source_db.delete",
)

_LOGIN_RE = re.compile(r"^[a-zA-Z0-9_.\-]{2,64}$")

__all__ = [
    "SUPERVISE_ROLES",
    "FORBIDDEN_ERP_WRITE_PATHS",
    "SuperviseAccount",
    "SuperviseAccountStore",
    "get_supervise_store",
    "reset_supervise_store",
    "set_supervise_store",
    "list_supervise_accounts",
    "create_supervise_account",
    "is_erp_write_forbidden",
    "assert_supervise_readonly",
]


def _utc_iso(ts: float | None = None) -> str:
    when = datetime.fromtimestamp(ts or time.time(), tz=timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class SuperviseAccount:
    """泽众侧监管账号（元数据）；永不写原 ERP。"""

    account_id: str
    tenant_id: str
    login: str
    display_name: str
    role: str
    active: bool = True
    can_write_erp: bool = False  # 永远 False
    can_enter_docs: bool = False  # 永远 False
    note: str = "泽众侧只读监管；禁止录入写路径"
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def as_dict(self) -> dict[str, Any]:
        return {
            "account_id": self.account_id,
            "tenant_id": self.tenant_id,
            "login": self.login,
            "display_name": self.display_name,
            "role": self.role,
            "active": self.active,
            "can_write_erp": False,
            "can_enter_docs": False,
            "forbidden_erp_write_paths": list(FORBIDDEN_ERP_WRITE_PATHS),
            "note": self.note,
            "created_at": _utc_iso(self.created_at),
            "updated_at": _utc_iso(self.updated_at),
            "readonly": True,
            "metadata_only": True,
            "source": "zezong_supervise",
        }


@dataclass
class SuperviseAccountStore:
    """进程内监管账号库（仅泽众侧元数据）。"""

    accounts: list[SuperviseAccount] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def list(
        self,
        *,
        tenant_id: str | None = None,
        role: str | None = None,
        active_only: bool = False,
    ) -> list[SuperviseAccount]:
        with self._lock:
            rows = list(self.accounts)
        if tenant_id:
            tid = str(tenant_id)
            rows = [a for a in rows if a.tenant_id == tid]
        if role:
            r = role.strip().lower()
            rows = [a for a in rows if a.role == r]
        if active_only:
            rows = [a for a in rows if a.active]
        rows.sort(key=lambda a: (a.tenant_id, a.login, a.account_id))
        return rows

    def get(self, account_id: str) -> SuperviseAccount | None:
        with self._lock:
            for a in self.accounts:
                if a.account_id == account_id:
                    return a
        return None

    def create(
        self,
        *,
        tenant_id: str,
        login: str,
        display_name: str,
        role: str = "readonly",
        note: str | None = None,
        account_id: str | None = None,
    ) -> SuperviseAccount:
        tid = str(tenant_id or "").strip()
        if not tid:
            raise ValueError("tenant_id is required")
        login_norm = (login or "").strip()
        if not _LOGIN_RE.match(login_norm):
            raise ValueError("login must be 2..64 chars [A-Za-z0-9_.-]")
        role_norm = (role or "readonly").strip().lower()
        if role_norm not in SUPERVISE_ROLES:
            raise ValueError(
                f"role must be one of {sorted(SUPERVISE_ROLES)}; got {role!r}"
            )
        with self._lock:
            for a in self.accounts:
                if a.tenant_id == tid and a.login == login_norm and a.active:
                    raise ValueError(f"login already exists for tenant: {login_norm}")
            now = time.time()
            acc = SuperviseAccount(
                account_id=account_id or f"sup_{uuid.uuid4().hex[:12]}",
                tenant_id=tid,
                login=login_norm,
                display_name=(display_name or login_norm).strip() or login_norm,
                role=role_norm,
                active=True,
                can_write_erp=False,
                can_enter_docs=False,
                note=(note or "泽众侧只读监管；禁止录入写路径").strip(),
                created_at=now,
                updated_at=now,
            )
            self.accounts.append(acc)
            return acc

    def deactivate(self, account_id: str) -> SuperviseAccount:
        with self._lock:
            for a in self.accounts:
                if a.account_id == account_id:
                    a.active = False
                    a.updated_at = time.time()
                    return a
        raise ValueError(f"unknown account_id: {account_id}")

    def clear(self) -> None:
        with self._lock:
            self.accounts.clear()


_STORE: SuperviseAccountStore | None = None
_STORE_LOCK = Lock()


def get_supervise_store() -> SuperviseAccountStore:
    global _STORE
    with _STORE_LOCK:
        if _STORE is None:
            _STORE = SuperviseAccountStore()
        return _STORE


def set_supervise_store(store: SuperviseAccountStore | None) -> None:
    global _STORE
    with _STORE_LOCK:
        _STORE = store


def reset_supervise_store() -> SuperviseAccountStore:
    store = SuperviseAccountStore()
    set_supervise_store(store)
    return store


def is_erp_write_forbidden(action_or_path: str) -> bool:
    """True if action is an ERP write / source-DB write path."""
    key = (action_or_path or "").strip().lower()
    if not key:
        return False
    if key in {p.lower() for p in FORBIDDEN_ERP_WRITE_PATHS}:
        return True
    # 宽松匹配：含 write/insert/update/delete/create 且指向 erp/source
    if any(tok in key for tok in ("erp.", "source_db", "source.", "gjp.")):
        if any(
            tok in key
            for tok in (
                "write",
                "insert",
                "update",
                "delete",
                "create",
                "adjust",
                "exec",
            )
        ):
            return True
    return False


def assert_supervise_readonly(action_or_path: str) -> None:
    """Raise if supervise account attempts an ERP write path."""
    if is_erp_write_forbidden(action_or_path):
        raise PermissionError(
            f"supervise accounts cannot use ERP write path: {action_or_path}"
        )


def list_supervise_accounts(
    *,
    tenant_id: str | None = None,
    role: str | None = None,
    active_only: bool = False,
    store: SuperviseAccountStore | None = None,
) -> dict[str, Any]:
    st = store or get_supervise_store()
    items = st.list(tenant_id=tenant_id, role=role, active_only=active_only)
    return {
        "report": "supervise_accounts",
        "items": [a.as_dict() for a in items],
        "count": len(items),
        "roles": sorted(SUPERVISE_ROLES),
        "forbidden_erp_write_paths": list(FORBIDDEN_ERP_WRITE_PATHS),
        "note": "无限监管账号·泽众侧元数据；不增加 ERP 录入席；禁止写原库",
        "readonly": True,
        "writes_source_erp": False,
    }


def create_supervise_account(
    *,
    tenant_id: str,
    login: str,
    display_name: str,
    role: str = "readonly",
    note: str | None = None,
    store: SuperviseAccountStore | None = None,
) -> dict[str, Any]:
    """创建监管账号（仅泽众侧元数据；永不写原 ERP）。"""
    st = store or get_supervise_store()
    acc = st.create(
        tenant_id=tenant_id,
        login=login,
        display_name=display_name,
        role=role,
        note=note,
    )
    return {
        "report": "supervise_account_created",
        "account": acc.as_dict(),
        "writes_source_erp": False,
        "metadata_only": True,
        "note": "POST 仅写泽众侧元数据；不触碰原 ERP",
    }
