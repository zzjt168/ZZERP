"""zz schema, core tables, RLS, zz_readonly

Revision ID: 20261119_0001
Revises:
Create Date: 2026-11-19

Sprint 1.1 + 1.2：执行 db/sql 下可审 SQL（幂等）。
升级可重复跑：SQL 使用 IF NOT EXISTS / DROP POLICY IF EXISTS。
降级：DROP SCHEMA zz CASCADE（开发环境用；生产勿轻用）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "20261119_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


def _exec_sql_file(name: str) -> None:
    """Execute a multi-statement SQL file via DBAPI (psycopg supports scripts)."""
    path = SQL_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"missing SQL file: {path}")
    sql = path.read_text(encoding="utf-8")
    bind = op.get_bind()
    raw = bind.connection.driver_connection
    # psycopg3: Connection.execute runs the full script
    if hasattr(raw, "execute"):
        raw.execute(sql)
    else:
        # fallback (psycopg2-style cursor)
        with raw.cursor() as cur:
            cur.execute(sql)


def upgrade() -> None:
    _exec_sql_file("001_schema_and_tables.sql")
    _exec_sql_file("002_rls_policies.sql")
    _exec_sql_file("003_zz_readonly_role.sql")


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(text("DROP SCHEMA IF EXISTS zz CASCADE"))
    # role 保留（可能被其它库引用）；如需删除由运维手工 DROP ROLE zz_readonly
