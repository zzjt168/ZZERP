"""AR day-cut freeze columns + ar_daycut_run

Revision ID: 20261119_0008
Revises: 20261119_0007
Create Date: 2026-11-19

必做包 J：010_ar_daycut.sql（接在 009_doc_soft_delete 之后）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "20261119_0008"
down_revision: Union[str, None] = "20261119_0007"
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
    _exec_sql_file("010_ar_daycut.sql")


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(text("DROP TABLE IF EXISTS zz.ar_daycut_run"))
    bind.execute(text("DROP INDEX IF EXISTS zz.ix_ar_ap_balance_freeze_run"))
    bind.execute(text("ALTER TABLE zz.ar_ap_balance DROP COLUMN IF EXISTS freeze_run_id"))
    bind.execute(text("ALTER TABLE zz.ar_ap_balance DROP COLUMN IF EXISTS frozen_at"))
