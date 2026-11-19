"""注入 / 护栏绕过用例（适配器只读 + AI SQL 护栏）。"""

from __future__ import annotations

import pytest

from zzgate.adapters.base import ForbiddenWriteError, assert_readonly_sql
from zzgate.core.demo_credentials import DEMO_TENANT_ID
from zzgate.services.sql_guardrail import SqlGuardrailError, validate_ai_sql


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM zz.md_product",
        "UPDATE zz.md_product SET name='x'",
        "INSERT INTO zz.md_product(tenant_id) VALUES (NULL)",
        "DROP TABLE zz.md_product",
        "EXEC sp_helptext",
        "TRUNCATE zz.md_product",
    ],
)
def test_readonly_rejects_writes(sql: str) -> None:
    with pytest.raises(ForbiddenWriteError):
        assert_readonly_sql(sql)


def test_ai_sql_allows_whitelisted_select() -> None:
    sql = (
        "SELECT partner_code, closing_fen FROM zz.v_ai_ar_top "
        f"WHERE tenant_id = '{DEMO_TENANT_ID}' LIMIT 10"
    )
    out = validate_ai_sql(sql, tenant_id=DEMO_TENANT_ID)
    assert "LIMIT" in out.upper()
    assert "v_ai_ar_top" in out


def test_ai_sql_rejects_non_whitelist_table() -> None:
    sql = f"SELECT * FROM zz.md_product WHERE tenant_id = '{DEMO_TENANT_ID}' LIMIT 5"
    with pytest.raises(SqlGuardrailError) as exc:
        validate_ai_sql(sql, tenant_id=DEMO_TENANT_ID)
    assert exc.value.code == "view_not_allowed"


def test_ai_sql_rejects_missing_tenant_predicate() -> None:
    sql = "SELECT * FROM zz.v_ai_sales_daily LIMIT 5"
    with pytest.raises(SqlGuardrailError) as exc:
        validate_ai_sql(sql, tenant_id=DEMO_TENANT_ID)
    assert exc.value.code == "missing_tenant_predicate"


def test_ai_sql_rejects_tenant_mismatch() -> None:
    other = "00000000-0000-4000-8000-0000000000bf"
    sql = f"SELECT * FROM zz.v_ai_sales_daily WHERE tenant_id = '{other}' LIMIT 5"
    with pytest.raises(SqlGuardrailError) as exc:
        validate_ai_sql(sql, tenant_id=DEMO_TENANT_ID)
    assert exc.value.code == "tenant_mismatch"


def test_ai_sql_injects_limit_when_missing() -> None:
    sql = f"SELECT * FROM zz.v_ai_sales_daily WHERE tenant_id = '{DEMO_TENANT_ID}'"
    out = validate_ai_sql(sql, tenant_id=DEMO_TENANT_ID)
    assert "LIMIT" in out.upper()


def test_ai_sql_rejects_huge_limit() -> None:
    sql = (
        f"SELECT * FROM zz.v_ai_sales_daily WHERE tenant_id = '{DEMO_TENANT_ID}' "
        "LIMIT 999999"
    )
    with pytest.raises(SqlGuardrailError) as exc:
        validate_ai_sql(sql, tenant_id=DEMO_TENANT_ID, max_limit=500)
    assert exc.value.code == "limit_out_of_range"


def test_ai_sql_rejects_multi_statement() -> None:
    sql = (
        f"SELECT * FROM zz.v_ai_sales_daily WHERE tenant_id = '{DEMO_TENANT_ID}' "
        "LIMIT 1; SELECT * FROM zz.md_product"
    )
    with pytest.raises(SqlGuardrailError) as exc:
        validate_ai_sql(sql, tenant_id=DEMO_TENANT_ID)
    assert exc.value.code == "multi_statement"


def test_ai_sql_rejects_write_via_guardrail() -> None:
    with pytest.raises(SqlGuardrailError) as exc:
        validate_ai_sql(
            "DELETE FROM zz.v_ai_sales_daily WHERE tenant_id = "
            f"'{DEMO_TENANT_ID}'",
            tenant_id=DEMO_TENANT_ID,
        )
    assert exc.value.code == "not_readonly"
