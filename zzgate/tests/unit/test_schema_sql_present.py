"""Static review gates — no Postgres required."""

from __future__ import annotations

from pathlib import Path

REQUIRED_SQL = (
    "001_schema_and_tables.sql",
    "002_rls_policies.sql",
    "003_zz_readonly_role.sql",
    "004_sync_state.sql",
    "005_ai_views.sql",
    "006_audit_api_call.sql",
    "007_ops_closed_loop.sql",
    "008_alerts_biz_daily.sql",
    "009_doc_soft_delete.sql",
    "010_ar_daycut.sql",
)

REQUIRED_TABLES = (
    "zz.tenant",
    "zz.tenant_secret",
    "zz.md_product",
    "zz.md_partner",
    "zz.doc_header",
    "zz.doc_line",
    "zz.ar_ap_balance",
    "zz.sync_log",
    "zz.sync_dead_letter",
    "zz.audit_log",
    "zz.usage_daily",
)

REQUIRED_TABLES_EXTRA = (
    "zz.sync_state",
)


def test_sql_files_exist(sql_dir: Path) -> None:
    for name in REQUIRED_SQL:
        assert (sql_dir / name).is_file(), name


def test_core_tables_declared(sql_dir: Path) -> None:
    ddl = (sql_dir / "001_schema_and_tables.sql").read_text(encoding="utf-8")
    for table in REQUIRED_TABLES:
        bare = table.split(".", 1)[1]
        assert f"CREATE TABLE IF NOT EXISTS zz.{bare}" in ddl, table
    extra = (sql_dir / "004_sync_state.sql").read_text(encoding="utf-8")
    for table in REQUIRED_TABLES_EXTRA:
        bare = table.split(".", 1)[1]
        assert f"CREATE TABLE IF NOT EXISTS zz.{bare}" in extra, table


def test_amounts_use_numeric(sql_dir: Path) -> None:
    ddl = (sql_dir / "001_schema_and_tables.sql").read_text(encoding="utf-8")
    assert "NUMERIC(18, 0)" in ddl
    # 金额列命名约定 *_fen
    assert "amount_fen" in ddl
    assert "total_amount_fen" in ddl


def test_doc_header_partition_skeleton(sql_dir: Path) -> None:
    ddl = (sql_dir / "001_schema_and_tables.sql").read_text(encoding="utf-8")
    assert "PARTITION BY RANGE (biz_date)" in ddl
    assert "doc_header_default" in ddl
    assert "doc_header_2026_11" in ddl


def test_rls_and_readonly_role_declared(sql_dir: Path) -> None:
    rls = (sql_dir / "002_rls_policies.sql").read_text(encoding="utf-8")
    role = (sql_dir / "003_zz_readonly_role.sql").read_text(encoding="utf-8")
    assert "ENABLE ROW LEVEL SECURITY" in rls
    assert "FORCE ROW LEVEL SECURITY" in rls
    assert "app.tenant_id" in rls
    assert "CREATE ROLE zz_readonly" in role
    assert "REVOKE INSERT, UPDATE, DELETE" in role


def test_migration_revision_exists() -> None:
    versions = (
        Path(__file__).resolve().parents[2]
        / "db"
        / "alembic"
        / "versions"
    )
    files = list(versions.glob("*zz_schema_core_rls.py"))
    assert files, "expected alembic revision for core schema+RLS"
    assert list(versions.glob("*sync_state.py")), "expected alembic revision for sync_state"
    assert list(versions.glob("*ai_views.py")), "expected alembic revision for AI views"
    assert list(versions.glob("*audit_api_call.py")), "expected alembic revision for api.call"
    assert list(versions.glob("*ops_closed_loop.py")), "expected alembic revision for ops closed-loop"
    assert list(versions.glob("*alerts_biz_daily.py")), "expected alembic revision for package E"
    assert list(versions.glob("*doc_soft_delete.py")), "expected alembic revision for package I"
    assert list(versions.glob("*ar_daycut.py")), "expected alembic revision for package J"


def test_ops_closed_loop_sql(sql_dir: Path) -> None:
    ddl = (sql_dir / "007_ops_closed_loop.sql").read_text(encoding="utf-8")
    assert "resolved" in ddl
    assert "CREATE TABLE IF NOT EXISTS zz.webhook_endpoint" in ddl
    assert "CREATE TABLE IF NOT EXISTS zz.webhook_delivery" in ddl
    assert "stock.low" in ddl
    assert "ENABLE ROW LEVEL SECURITY" in ddl


def test_alerts_biz_daily_sql(sql_dir: Path) -> None:
    ddl = (sql_dir / "008_alerts_biz_daily.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS zz.stock_snapshot" in ddl
    assert "CREATE TABLE IF NOT EXISTS zz.rpt_daily" in ddl
    assert "CREATE OR REPLACE VIEW zz.v_ai_stock_low" in ddl
    assert "CREATE OR REPLACE VIEW zz.v_ai_biz_daily" in ddl
    assert "safety_qty" in ddl
    assert "qty_on_hand < s.safety_qty" in ddl


def test_doc_soft_delete_sql(sql_dir: Path) -> None:
    ddl = (sql_dir / "009_doc_soft_delete.sql").read_text(encoding="utf-8")
    assert "deleted_at" in ddl
    assert "ADD COLUMN IF NOT EXISTS deleted_at" in ddl
    assert "h.deleted_at IS NULL" in ddl


def test_ar_daycut_sql(sql_dir: Path) -> None:
    ddl = (sql_dir / "010_ar_daycut.sql").read_text(encoding="utf-8")
    assert "ADD COLUMN IF NOT EXISTS frozen_at" in ddl
    assert "ADD COLUMN IF NOT EXISTS freeze_run_id" in ddl
    assert "CREATE TABLE IF NOT EXISTS zz.ar_daycut_run" in ddl
    assert "ENABLE ROW LEVEL SECURITY" in ddl


def test_package_layout() -> None:
    root = Path(__file__).resolve().parents[2]
    for rel in (
        "src/zzgate/core",
        "src/zzgate/models",
        "src/zzgate/repo",
        "src/zzgate/adapters",
        "src/zzgate/api",
        "src/zzgate/services",
        "src/zzgate/tasks",
        "tests/unit",
        "tests/security",
        "deploy",
        "config",
    ):
        assert (root / rel).exists(), rel
