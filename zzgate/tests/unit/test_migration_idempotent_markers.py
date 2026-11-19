"""Ensure SQL is written for safe re-runs / review."""

from __future__ import annotations

from pathlib import Path


def test_schema_sql_idempotent_markers(sql_dir: Path) -> None:
    ddl = (sql_dir / "001_schema_and_tables.sql").read_text(encoding="utf-8")
    assert "CREATE SCHEMA IF NOT EXISTS zz" in ddl
    assert "CREATE TABLE IF NOT EXISTS" in ddl
    assert "CREATE INDEX IF NOT EXISTS" in ddl


def test_rls_sql_idempotent_markers(sql_dir: Path) -> None:
    rls = (sql_dir / "002_rls_policies.sql").read_text(encoding="utf-8")
    assert "DROP POLICY IF EXISTS" in rls
    assert "CREATE OR REPLACE FUNCTION zz.current_tenant_id" in rls


def test_role_sql_idempotent_markers(sql_dir: Path) -> None:
    role = (sql_dir / "003_zz_readonly_role.sql").read_text(encoding="utf-8")
    assert "IF NOT EXISTS" in role
    assert "zz_readonly" in role


def test_sync_state_sql_idempotent_markers(sql_dir: Path) -> None:
    ddl = (sql_dir / "004_sync_state.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS zz.sync_state" in ddl
    assert "ENABLE ROW LEVEL SECURITY" in ddl


def test_ai_views_sql_replaceable(sql_dir: Path) -> None:
    ddl = (sql_dir / "005_ai_views.sql").read_text(encoding="utf-8")
    assert "CREATE OR REPLACE VIEW zz.v_ai_sales_daily" in ddl
    assert "CREATE OR REPLACE FUNCTION zz.mask_phone" in ddl


def test_audit_api_call_sql_idempotent(sql_dir: Path) -> None:
    ddl = (sql_dir / "006_audit_api_call.sql").read_text(encoding="utf-8")
    assert "DROP CONSTRAINT IF EXISTS audit_log_event_type_check" in ddl
    assert "'api.call'" in ddl
    core = (sql_dir / "001_schema_and_tables.sql").read_text(encoding="utf-8")
    assert "'api.call'" in core


def test_ops_closed_loop_sql_idempotent(sql_dir: Path) -> None:
    ddl = (sql_dir / "007_ops_closed_loop.sql").read_text(encoding="utf-8")
    assert "DROP CONSTRAINT IF EXISTS" in ddl
    assert "CREATE TABLE IF NOT EXISTS zz.webhook_endpoint" in ddl
    assert "DROP POLICY IF EXISTS" in ddl


def test_alerts_biz_daily_sql_idempotent(sql_dir: Path) -> None:
    ddl = (sql_dir / "008_alerts_biz_daily.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS zz.stock_snapshot" in ddl
    assert "CREATE OR REPLACE VIEW zz.v_ai_stock_low" in ddl
    assert "DROP POLICY IF EXISTS" in ddl


def test_doc_soft_delete_sql_idempotent(sql_dir: Path) -> None:
    ddl = (sql_dir / "009_doc_soft_delete.sql").read_text(encoding="utf-8")
    assert "ADD COLUMN IF NOT EXISTS deleted_at" in ddl
    assert "CREATE INDEX IF NOT EXISTS ix_doc_header_tenant_deleted" in ddl
    assert "CREATE OR REPLACE VIEW zz.v_ai_sales_daily" in ddl


def test_ar_daycut_sql_idempotent(sql_dir: Path) -> None:
    ddl = (sql_dir / "010_ar_daycut.sql").read_text(encoding="utf-8")
    assert "ADD COLUMN IF NOT EXISTS frozen_at" in ddl
    assert "CREATE TABLE IF NOT EXISTS zz.ar_daycut_run" in ddl
    assert "DROP POLICY IF EXISTS" in ddl
    assert "ENABLE ROW LEVEL SECURITY" in ddl


def test_no_literal_secrets_in_examples() -> None:
    root = Path(__file__).resolve().parents[2]
    env_example = (root / "config" / ".env.example").read_text(encoding="utf-8")
    assert "CHANGE_ME" in env_example or "replace-with" in env_example
    assert "sk_live" not in env_example.lower()
    yaml = (root / "config" / "settings.example.yaml").read_text(encoding="utf-8")
    assert "CHANGE_ME" in yaml
    gjp_map = (root / "config" / "mapping.gjp.example.yaml").read_text(encoding="utf-8")
    assert "password" not in gjp_map.lower()
    assert "Server=" not in gjp_map
    fixture = (root / "examples" / "gjp_mock_rows.json").read_text(encoding="utf-8")
    assert "脱敏" in fixture or "mock" in fixture.lower()
    assert "PWD=" not in fixture.upper()
