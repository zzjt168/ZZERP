"""AI 视图可审 SQL 静态验收（无 PG 也可跑）。"""

from __future__ import annotations

from pathlib import Path


def test_ai_views_sql_present(sql_dir: Path) -> None:
    path = sql_dir / "005_ai_views.sql"
    assert path.is_file()
    ddl = path.read_text(encoding="utf-8")
    assert "CREATE OR REPLACE VIEW zz.v_ai_sales_daily" in ddl
    assert "CREATE OR REPLACE VIEW zz.v_ai_ar_top" in ddl
    assert "zz.mask_phone" in ddl
    assert "phone_masked" in ddl
    assert "GRANT SELECT ON zz.v_ai_sales_daily TO zz_readonly" in ddl
    assert "GRANT SELECT ON zz.v_ai_ar_top TO zz_readonly" in ddl
    assert "zz.mask_phone(p.phone_masked)" in ddl


def test_ai_views_migration_exists() -> None:
    versions = (
        Path(__file__).resolve().parents[2] / "db" / "alembic" / "versions"
    )
    assert list(versions.glob("*ai_views.py"))
