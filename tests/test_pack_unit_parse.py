"""品名包装单位解析验收（端子 + 胶壳 · 对齐管家婆单位信息）。"""
from __future__ import annotations

from zezong.pack_unit_parse import (
    normalize_fused_pn_qty,
    parse_pack_units_from_name,
    suggest_piece_cost,
)


def _rates(plan) -> dict[str, float]:
    return {n: r for n, r, _b in plan.units}


def test_terminal_5_928999_style():
    p = parse_pack_units_from_name("山东端子5-928999-1-HY 13K/R 52K/X=11.16KG")
    assert p is not None
    assert p.kind == "terminal"
    assert _rates(p) == {"个": 1.0, "盘": 13000.0, "箱": 52000.0}
    assert "1/4/52000" in p.ratio_label.replace(".0", "")


def test_terminal_1123343_2():
    p = parse_pack_units_from_name("端子 1123343-2，11K/R 44K/X=11.26KG")
    assert p is not None
    assert _rates(p)["盘"] == 11000.0
    assert _rates(p)["箱"] == 44000.0
    assert abs((_rates(p)["箱"] / _rates(p)["盘"]) - 4) < 1e-9


def test_terminal_7_2435190_1():
    p = parse_pack_units_from_name("端子7-2435190-1；6500/R 26K/X=8.36KG")
    assert p is not None
    assert _rates(p) == {"个": 1.0, "盘": 6500.0, "箱": 26000.0}


def test_terminal_1241380_1():
    p = parse_pack_units_from_name("端子1241380-1-(2434757-1)，4500/R 13500/X=7.66KG")
    assert p is not None
    assert _rates(p) == {"个": 1.0, "盘": 4500.0, "箱": 13500.0}


def test_terminal_ks_6_928918():
    p = parse_pack_units_from_name(
        "昆山端子6-928918-1；/6-2435193-1 /13K/R 39K/X=10.22KG V=60*60*15"
    )
    assert p is not None
    assert _rates(p) == {"个": 1.0, "盘": 13000.0, "箱": 39000.0}


def test_housing_174262_2_gjp_parity():
    """管家婆详情：1包=100个、1箱=1200个 → 箱/包/个=1/12/1200；成本按个。"""
    p = parse_pack_units_from_name("胶壳 174262-2；100/D 1200/X=10.9KG V=47*32*29")
    assert p is not None
    assert p.kind == "housing"
    assert _rates(p) == {"个": 1.0, "包": 100.0, "箱": 1200.0}
    assert abs((_rates(p)["箱"] / _rates(p)["包"]) - 12) < 1e-9
    assert "1/12/1200" in p.ratio_label.replace(".0", "")
    # 成本已是元/个则不折
    new, reason = suggest_piece_cost(0.6973, 0.65, p)
    assert new == 0.6973
    assert reason == "already_piece_vs_price"


def test_housing_box_only():
    p = parse_pack_units_from_name("胶壳；1-965640-1； 1500/X=6.42KG V=39*29*20")
    assert p is not None
    assert _rates(p) == {"个": 1.0, "箱": 1500.0}


def test_housing_pack_only():
    p = parse_pack_units_from_name("胶壳；1-967621-2；1200/D")
    assert p is not None
    assert _rates(p) == {"个": 1.0, "包": 1200.0}


def test_housing_pack_and_box():
    p = parse_pack_units_from_name("胶壳 1-967644-1 450/D 2700/X=8.38KG V=40*30*20")
    assert p is not None
    assert _rates(p) == {"个": 1.0, "包": 450.0, "箱": 2700.0}
    assert abs((_rates(p)["箱"] / _rates(p)["包"]) - 6) < 1e-9


def test_housing_fused_pn_qty():
    assert "1-967644-1 450/D" in normalize_fused_pn_qty("胶壳 1-967644-1450/D 2700/X")
    p = parse_pack_units_from_name("胶壳 1-967644-1450/D 2700/X=8.38KG V=40*30*20")
    assert p is not None
    assert _rates(p) == {"个": 1.0, "包": 450.0, "箱": 2700.0}


def test_fold_box_cost_to_piece():
    p = parse_pack_units_from_name("山东端子5-928999-1 13K/R 52K/X=11.16KG")
    assert p is not None
    new, reason = suggest_piece_cost(2496.0, 0.06, p)
    assert reason.startswith("fold_by_")
    assert abs(new - 2496.0 / 52000.0) < 1e-9
