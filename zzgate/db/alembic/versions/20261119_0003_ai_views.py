"""AI views v_ai_sales_daily / v_ai_ar_top + mask_phone

Revision ID: 20261119_0003
Revises: 20261119_0002
Create Date: 2026-11-19

Sprint 2.7：可审 SQL 005_ai_views.sql。
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "20261119_0003"
down_revision: Union[str, None] = "20261119_0002"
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
    _exec_sql_file("005_ai_views.sql")


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(text("DROP VIEW IF EXISTS zz.v_ai_ar_top"))
    bind.execute(text("DROP VIEW IF EXISTS zz.v_ai_sales_daily"))
    bind.execute(text("DROP FUNCTION IF EXISTS zz.mask_phone(text)"))
