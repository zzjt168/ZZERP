"""Alerts + biz daily: stock_snapshot, rpt_daily, AI views

Revision ID: 20261119_0006
Revises: 20261119_0005
Create Date: 2026-11-19

必做包 E：008_alerts_biz_daily.sql（接在 007_ops_closed_loop 之后）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "20261119_0006"
down_revision: Union[str, None] = "20261119_0005"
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
    _exec_sql_file("008_alerts_biz_daily.sql")


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(text("DROP VIEW IF EXISTS zz.v_ai_biz_daily"))
    bind.execute(text("DROP VIEW IF EXISTS zz.v_ai_stock_low"))
    bind.execute(text("DROP TABLE IF EXISTS zz.rpt_daily"))
    bind.execute(text("DROP TABLE IF EXISTS zz.stock_snapshot"))
