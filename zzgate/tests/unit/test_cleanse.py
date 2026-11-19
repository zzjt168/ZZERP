"""清洗规则 7 条单测。"""

from __future__ import annotations

from decimal import Decimal

import pytest

from zzgate.services.cleanse import (
    CleanseReject,
    cleanse_batch,
    cleanse_row,
    dedupe_rows,
    ensure_utf8,
    parse_biz_date,
    to_numeric_fen,
    yuan_to_fen,
)


def test_rule_amount_to_fen() -> None:
    assert yuan_to_fen(1.5) == 150
    assert yuan_to_fen("88.5") == 8850
    assert yuan_to_fen(20) == 2000
    assert yuan_to_fen(Decimal("0.3")) == 30
    assert yuan_to_fen(None) is None
    with pytest.raises(CleanseReject):
        yuan_to_fen("not-a-number")


def test_rule_empty_to_none_and_required() -> None:
    row, modified = cleanse_row(
        "md_product",
        {"sku_code": "SKU-1", "name": "螺栓", "barcode": "  "},
        amount_fields_yuan=("list_price_fen",),
    )
    assert row["barcode"] is None
    assert modified is True
    with pytest.raises(CleanseReject) as ei:
        cleanse_row("doc_header", {"doc_no": "", "doc_type": "sale_out", "biz_date": "2026-11-01"})
    assert ei.value.code == "REQUIRED_MISSING"


def test_rule_four_date_formats() -> None:
    assert parse_biz_date("2026-11-01").isoformat() == "2026-11-01"
    assert parse_biz_date("2026/11/02").isoformat() == "2026-11-02"
    assert parse_biz_date("20261103").isoformat() == "2026-11-03"
    assert parse_biz_date("2026-11-04 15:30:00").isoformat() == "2026-11-04"
    with pytest.raises(CleanseReject):
        parse_biz_date("11-04-2026")


def test_rule_utf8() -> None:
    assert ensure_utf8("枣阳") == "枣阳"
    assert ensure_utf8(b"\xff\xfe bad").endswith("bad") or "\ufffd" in ensure_utf8(
        b"\xff\xfe"
    )


def test_rule_dedupe() -> None:
    rows = [
        {"sku_code": "A", "name": "1"},
        {"sku_code": "A", "name": "2"},
        {"sku_code": "B", "name": "3"},
    ]
    out, dup = dedupe_rows("md_product", rows)
    assert dup == 1
    assert len(out) == 2
    assert out[0]["name"] == "2"


def test_rule_numeric_no_float_residue() -> None:
    assert to_numeric_fen(150, already_fen=True) == 150
    assert isinstance(to_numeric_fen(1.5), int)
    row, _ = cleanse_row(
        "doc_header",
        {
            "doc_no": "X1",
            "doc_type": "sale_out",
            "biz_date": "2026-11-01",
            "total_amount_fen": 12.34,
        },
        amount_fields_yuan=("total_amount_fen",),
    )
    assert row["total_amount_fen"] == 1234
    assert type(row["total_amount_fen"]) is int


def test_rule_quality_counters() -> None:
    rows = [
        {
            "doc_no": "A",
            "doc_type": "sale_out",
            "biz_date": "2026-11-01",
            "total_amount_fen": 1.0,
        },
        {
            "doc_no": "A",
            "doc_type": "sale_out",
            "biz_date": "2026-11-01",
            "total_amount_fen": 2.0,
        },
        {"doc_no": "", "doc_type": "sale_out", "biz_date": "2026-11-01"},
    ]
    good, rejected, counters = cleanse_batch(
        "doc_header", rows, amount_fields_yuan=("total_amount_fen",)
    )
    assert counters.rows_in == 3
    assert counters.rows_rejected == 1
    assert counters.rows_duplicate == 1
    assert counters.rows_ok == 1
    assert len(good) == 1
    assert good[0]["total_amount_fen"] == 200
    assert len(rejected) == 1
    assert "rows_ok" in counters.as_dict()
