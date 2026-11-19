"""Ops closed-loop: dead-letter resolved + webhook tables

Revision ID: 20261119_0005
Revises: 20261119_0004
Create Date: 2026-11-19

必做包 B：007_ops_closed_loop.sql（接在 006_audit_api_call 之后）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "20261119_0005"
down_revision: Union[str, None] = "20261119_0004"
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
    _exec_sql_file("007_ops_closed_loop.sql")


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(text("DROP TABLE IF EXISTS zz.webhook_delivery"))
    bind.execute(text("DROP TABLE IF EXISTS zz.webhook_endpoint"))
    # 恢复旧 CHECK（无 resolved）
    bind.execute(
        text(
            """
            ALTER TABLE zz.sync_dead_letter
                DROP CONSTRAINT IF EXISTS sync_dead_letter_status_check
            """
        )
    )
    bind.execute(
        text(
            """
            ALTER TABLE zz.sync_dead_letter
                ADD CONSTRAINT sync_dead_letter_status_check
                CHECK (status IN ('open', 'retried', 'discarded'))
            """
        )
    )
