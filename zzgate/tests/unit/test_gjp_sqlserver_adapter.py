"""GjpSqlServerAdapter：mock 分页、超时、只读。"""

from __future__ import annotations

from pathlib import Path

import pytest

from zzgate.adapters.base import ForbiddenWriteError, assert_readonly_sql
from zzgate.adapters.gjp_sqlserver import (
    DEFAULT_TIMEOUT_SECONDS,
    MAX_PAGE_SIZE,
    GjpSqlServerAdapter,
    MockSqlExecutor,
    load_mock_fixture,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples" / "gjp_mock_rows.json"
MAPPING = ROOT / "config" / "mapping.gjp.example.yaml"


def test_mock_fixture_loads() -> None:
    tables = load_mock_fixture(FIXTURE)
    assert "Ptype" in tables
    assert "DlySale" in tables
    assert len(tables["DlySale"]) >= 4


def test_connection_and_readonly() -> None:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE, page_size=2)
    assert adapter.test_connection() is True
    assert adapter.timeout_seconds == DEFAULT_TIMEOUT_SECONDS
    with pytest.raises(ForbiddenWriteError):
        assert_readonly_sql("UPDATE Ptype SET fullname='x'")
    adapter.close()


def test_pagination_cap_5000() -> None:
    # 构造超过一页的 mock
    rows = [{"typeid": str(i), "usercode": f"S{i}", "fullname": f"n{i}", "preprice1": 1.0} for i in range(12)]
    executor = MockSqlExecutor({"Ptype": rows})
    adapter = GjpSqlServerAdapter(MAPPING, executor=executor, page_size=5)
    got = list(adapter.fetch_master("md_product"))
    assert len(got) == 12
    # 每批 SQL 带 FETCH NEXT ≤ 5000
    for sql in executor.statements:
        if "FETCH" in sql.upper():
            assert "FETCH NEXT 5 ROWS" in sql.upper() or "FETCH NEXT 5000" in sql.upper()
    from zzgate.adapters.base import AdapterError

    with pytest.raises(AdapterError):
        GjpSqlServerAdapter(MAPPING, executor=executor, page_size=MAX_PAGE_SIZE + 1)


def test_map_to_udm_with_cleanse_and_rejects() -> None:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE)
    docs = list(adapter.map_to_udm("doc_header", adapter.fetch_docs()))
    good = [d for d in docs if "_reject" not in d]
    bad = [d for d in docs if "_reject" in d]
    assert len(bad) == 1
    assert bad[0]["_reject"]["code"] == "REQUIRED_MISSING"
    assert all(isinstance(d["total_amount_fen"], int) for d in good)
    # 四种日期均解析为 ISO 日期
    dates = {d["biz_date"] for d in good}
    assert "2026-11-01" in dates
    assert "2026-11-02" in dates
    assert "2026-11-03" in dates
    assert "2026-11-04" in dates


def test_executor_rejects_write_sql() -> None:
    ex = MockSqlExecutor({"Ptype": []})
    with pytest.raises(ForbiddenWriteError):
        ex.execute("DELETE FROM Ptype")
