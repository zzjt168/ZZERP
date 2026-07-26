"""管家婆概况四卡算法回归（2026-07 对拍样本）。"""
from __future__ import annotations

from zezong.gjp_kpi import fee_bill_amount_from_detail, overview_kpi, sales_pure_kpi


def test_overview_kpi_july_parity_sample():
    k = overview_kpi(
        outbound_amt=2562491.08,
        sales_return_amt=73681.91,
        other_in_amt=740.0,
        outbound_cost=1943782.1631,
        sales_return_cost=56210.05,
        other_expense_amt=5040.0,
        other_out_amt=560.0,
    )
    assert abs(k["sales_amt"] - 2489549.17) < 0.02
    assert abs(k["sales_cost"] - 1887572.11) < 0.02
    assert abs(k["expense_amt"] - 5600.0) < 0.02
    assert abs(k["profit_amt"] - 596377.06) < 0.02
    assert k["kpi_basis"] == "gjp_business_realtime_survey"


def test_sales_pure_excludes_other_in_out():
    k = sales_pure_kpi(
        outbound_amt=2562491.08,
        sales_return_amt=73681.91,
        outbound_cost=1943782.1631,
        sales_return_cost=56210.05,
    )
    assert abs(k["sales_amt"] - 2488809.17) < 0.02
    assert abs(k["sales_cost"] - 1887572.11) < 0.02


def test_fee_bill_ignores_additional_list():
    detail = {
        "Total": 5000.0,
        "FeeDetailList": [{"AccName": "提成", "Total": 5000.0}],
        "AdditionalList": [{"AccName": "现金", "Total": 5000.0}],
    }
    assert fee_bill_amount_from_detail(detail) == 5000.0
    detail2 = {
        "Total": 0,
        "FeeDetailList": [{"Total": 40.0}],
        "AdditionalList": [{"Total": 40.0}],
    }
    assert fee_bill_amount_from_detail(detail2) == 40.0
