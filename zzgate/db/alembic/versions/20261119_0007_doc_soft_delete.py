"""Doc soft-delete tombstone: deleted_at on doc_header

Revision ID: 20261119_0007
Revises: 20261119_0006
Create Date: 2026-11-19

必做包 I：009_doc_soft_delete.sql（接在 008_alerts_biz_daily 之后）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "20261119_0007"
down_revision: Union[str, None] = "20261119_0006"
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
    _exec_sql_file("009_doc_soft_delete.sql")


def downgrade() -> None:
    bind = op.get_bind()
    # restore Sprint 2.7 view without deleted_at filter
    bind.execute(
        text(
            """
CREATE OR REPLACE VIEW zz.v_ai_sales_daily AS
SELECT
    h.tenant_id,
    h.biz_date,
    COUNT(*)::INT AS doc_count,
    COALESCE(SUM(h.total_qty), 0)::NUMERIC(18, 4) AS qty_sum,
    COALESCE(SUM(h.total_amount_fen), 0)::NUMERIC(18, 0) AS sales_fen,
    COALESCE(SUM(h.tax_amount_fen), 0)::NUMERIC(18, 0) AS tax_fen
FROM zz.doc_header h
WHERE h.doc_type = 'sale_out'
  AND h.status = 'posted'
GROUP BY h.tenant_id, h.biz_date
"""
        )
    )
    bind.execute(text("DROP INDEX IF EXISTS zz.ix_doc_header_tenant_deleted"))
    bind.execute(text("ALTER TABLE zz.doc_header DROP COLUMN IF EXISTS deleted_at"))
