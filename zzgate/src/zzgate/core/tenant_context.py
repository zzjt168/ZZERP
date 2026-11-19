"""Tenant context for RLS session GUC app.tenant_id."""

from __future__ import annotations

from contextvars import ContextVar
from typing import Optional
from uuid import UUID

_current_tenant: ContextVar[Optional[UUID]] = ContextVar("zz_tenant_id", default=None)


def set_tenant_id(tenant_id: UUID | None) -> None:
    _current_tenant.set(tenant_id)


def get_tenant_id() -> UUID | None:
    return _current_tenant.get()


def tenant_guc_sql(tenant_id: UUID) -> str:
    """Return SET LOCAL statement for Postgres RLS (parameterize at call site)."""
    return "SELECT set_config('app.tenant_id', :tenant_id, true)"
