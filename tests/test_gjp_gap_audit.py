"""销售单缺口自检：按单号流水号发现缺口 + 补拉计划 + 销售分析上月汇总对账。"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from zezong import gjp_gap_audit
from zezong.erp_store import ErpStore


@pytest.fixture()
def store(tmp_path: Path) -> ErpStore:
    return ErpStore({"data_hub": str(tmp_path)})


def _doc(store: ErpStore, doc_type: str, doc_no: str, doc_date: str, amt: float, cost: float = 0.0,
         sp: str = "王经理") -> None:
    with store._conn() as con:  # noqa: SLF001
        con.execute(
            "INSERT INTO documents(doc_type,doc_no,doc_date,partner_name,status,total_qty,total_amt,"
            "warehouse,created_at,salesperson,cost_total) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (doc_type, doc_no, doc_date, "客户A", "confirmed", 1, amt, "默认仓", "2026-12-01 00:00:00", sp, cost),
        )


def test_find_gaps_by_daily_sequence(store: ErpStore):
    _doc(store, "outbound", "XSD2611190003", "2026-11-19", 10)
    _doc(store, "outbound", "XSD2611190004", "2026-11-19", 10)
    _doc(store, "outbound", "XSD2611200001", "2026-11-20", 10)
    rep = gjp_gap_audit.find_gaps(store, kinds=["outbound"], since="2026-11-01", until="2026-12-31")
    k = rep["kinds"]["outbound"]
    assert k["gap_days"] == ["2026-11-19"]
    assert k["missing_est"] == 2
    assert k["earliest_gap"] == "2026-11-19"


def test_find_gaps_zero_day_uses_sales_orders(store: ErpStore):
    for i in range(1, 4):
        _doc(store, "so", f"XSDD26110400{i:02d}", "2026-11-04", 100)
    _doc(store, "outbound", "XSD2611050001", "2026-11-05", 10)
    rep = gjp_gap_audit.find_gaps(store, kinds=["outbound"], since="2026-11-01", until="2026-12-31")
    k = rep["kinds"]["outbound"]
    assert "2026-11-04" in k["gap_days"]
    assert k["detail"]["2026-11-04"]["zero_day"] is True


def test_no_gap_when_sequence_complete(store: ErpStore):
    for i in range(1, 4):
        _doc(store, "outbound", f"XSD26112100{i:02d}", "2026-11-21", 10)
    rep = gjp_gap_audit.find_gaps(store, kinds=["outbound"], since="2026-11-01", until="2026-12-31")
    assert rep["kinds"]["outbound"]["missing_est"] == 0
    assert rep["kinds"]["outbound"]["earliest_gap"] is None


def test_plan_catchup_starts_at_earliest_gap(store: ErpStore):
    _doc(store, "outbound", "XSD2611190003", "2026-11-19", 10)
    _doc(store, "outbound", "XSD2612100001", "2026-12-10", 10)
    plan = gjp_gap_audit.plan_catchup(store, kinds=["outbound"])
    assert plan["outbound"] == "2026-11-19"


def test_last_month_sales_analysis_is_gap_sensitive(store: ErpStore):
    """上月 = 出库 - 销退；缺单时汇总偏小，补齐后与管家婆一致（口径不变，数据补齐）。"""
    _doc(store, "outbound", "XSD2611190002", "2026-11-19", 100, 70)
    _doc(store, "sales_return", "XSTH2611200001", "2026-11-20", 10, 7)
    today = date(2026, 12, 13)
    d0, d1 = ErpStore.period_date_range("last_month", today=today)
    assert (d0, d1) == ("2026-11-01", "2026-11-30")
    with store._conn() as con:  # noqa: SLF001
        def net() -> float:
            return float(con.execute(
                "SELECT COALESCE(SUM(CASE WHEN doc_type='outbound' THEN total_amt ELSE -total_amt END),0) "
                "FROM documents WHERE status='confirmed' AND doc_type IN ('outbound','sales_return') "
                "AND doc_date>=? AND doc_date<=?", (d0, d1)).fetchone()[0])
        assert net() == 90.0
    _doc(store, "outbound", "XSD2611190001", "2026-11-19", 50, 35)
    with store._conn() as con:  # noqa: SLF001
        assert float(con.execute(
            "SELECT SUM(total_amt) FROM documents WHERE doc_type='outbound'").fetchone()[0]) == 150.0


def test_incremental_hook_skips_without_session():
    from zezong.gjp_one_click import _catch_up_sales_gaps

    out = {"session_ok": False, "summary": "x"}
    assert _catch_up_sales_gaps({}, out) is out
    assert "gap_catchup" not in out


def test_incremental_hook_appends_summary(monkeypatch):
    from zezong import gjp_one_click

    fake_before = {"kinds": {"outbound": {"missing_est": 5, "earliest_gap": "2026-11-01"}}}
    fake_after = {"kinds": {"outbound": {"missing_est": 0, "earliest_gap": None}}}
    monkeypatch.setattr(
        gjp_gap_audit, "catch_up", lambda cfg=None, **k: {"ok": True, "before": fake_before, "after": fake_after}
    )
    out = gjp_one_click._catch_up_sales_gaps({}, {"session_ok": True, "summary": "没有新数据"})
    assert "outbound 约缺 5 张" in out["summary"]
    assert out["gap_catchup"]["after"] == ""
