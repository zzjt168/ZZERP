"""audit_log event_type includes api.call

Revision ID: 20261119_0004
Revises: 20261119_0003
Create Date: 2026-11-19

Sprint 3.1：可审 SQL 006_audit_api_call.sql。
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence, Union

from alembic import op

revision: str = "20261119_0004"
down_revision: Union[str, None] = "20261119_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


def _exec_sql_file(name: str) -> None:
    path = SQL_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"missing SQL file: {path}")
    sql = path.read_text(encoding="utf-8")
    bind = op.get_bind()
    raw = bind.connection.driver_connection
    if hasattr(raw, "execute"):
        raw.execute(sql)
    else:
        with raw.cursor() as cur:
            cur.execute(sql)


def upgrade() -> None:
    _exec_sql_file("006_audit_api_call.sql")


def downgrade() -> None:
    # Restore pre-Sprint-3 CHECK without api.call
    bind = op.get_bind()
    raw = bind.connection.driver_connection
    sql = """
ALTER TABLE zz.audit_log DROP CONSTRAINT IF EXISTS audit_log_event_type_check;
ALTER TABLE zz.audit_log
    ADD CONSTRAINT audit_log_event_type_check
    CHECK (event_type IN (
        'auth.ok', 'auth.fail', 'api.access', 'api.deny',
        'sync.start', 'sync.end', 'sync.fail',
        'ai.query', 'ai.alert', 'admin.change', 'secret.rotate'
    ));
"""
    if hasattr(raw, "execute"):
        raw.execute(sql)
    else:
        with raw.cursor() as cur:
            cur.execute(sql)
