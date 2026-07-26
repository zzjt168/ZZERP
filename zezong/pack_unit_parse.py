"""品名包装单位解析（端子 R/X · 胶壳 D/X）→ 基本单位「个」换算率。

老板口径（2026-07-27）+ 管家婆商品详情对照（174262-2）：
- 端子：`13K/R 52K/X` → 1盘=R个、1箱=X个 → 箱/盘/个 = 1:(X/R):X
- 胶壳：`100/D 1200/X` → 管家婆单位信息：1包=100个、1箱=1200个
  → 箱/包/个 = 1:(X/D):X = 1/12/1200
- `/D` 在管家婆里对应辅助单位「包」（不是「袋」）
- 成本价按 PCS（个）；库存展示可拆成 包/箱，总量仍以个为准

库存与成本一律折到「个」(PCS)。K 后缀 ×1000。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


_QTY = r"(\d+(?:\.\d+)?)\s*([Kk]?)"
_RE_R = re.compile(_QTY + r"\s*/\s*R\b", re.I)
_RE_X = re.compile(_QTY + r"\s*/\s*X\b", re.I)
_RE_D = re.compile(_QTY + r"\s*/\s*D\b", re.I)
# 货号末位与包装量粘连：1-967644-1450/D → 1-967644-1 450/D
_RE_FUSED_PN_QTY = re.compile(
    r"(\d+-\d+-)(\d)(\d{2,})(\s*/\s*[RXD]\b)",
    re.I,
)

# 开单单位别名 → 标准名（写入 product_units 的正式名）
UNIT_ALIASES: dict[str, str] = {
    "个": "个",
    "pcs": "个",
    "pcs（个）": "个",
    "pcs(个)": "个",
    "盘": "盘",
    "reel": "盘",
    "r": "盘",
    "包": "包",
    "袋": "包",  # 历史误写；管家婆 /D = 包
    "pack": "包",
    "d": "包",
    "箱": "箱",
    "ctn": "箱",
    "case": "箱",
    "x": "箱",
}


def canonical_unit_name(name: str) -> str:
    key = (name or "").strip().lower()
    return UNIT_ALIASES.get(key, (name or "").strip())


def normalize_fused_pn_qty(name: str) -> str:
    """拆开「货号末位+包装量」粘连，避免 450/D 被吃成 1450/D。"""
    return _RE_FUSED_PN_QTY.sub(r"\1\2 \3\4", name or "")


def parse_pack_qty(num: str, suffix: str) -> float:
    """把品名里的数量片段变成个数：`13`+`K`→13000，`6500`+``→6500。"""
    n = float(num)
    if (suffix or "").upper() == "K":
        n *= 1000.0
    return n


@dataclass(frozen=True)
class PackUnitPlan:
    """解析结果：写入 product_units 的方案。"""

    kind: str  # terminal | housing | unknown
    base_unit: str  # 个
    units: tuple[tuple[str, float, bool], ...]  # (unit_name, rate, is_base)
    per_reel: float | None = None  # /R → 盘
    per_pack: float | None = None  # /D → 包
    per_box: float | None = None  # /X → 箱
    ratio_label: str = ""  # 如 箱/包/个=1/12/1200
    source: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "base_unit": self.base_unit,
            "units": [
                {"unit_name": n, "rate": r, "is_base": int(b)} for n, r, b in self.units
            ],
            "per_reel": self.per_reel,
            "per_pack": self.per_pack,
            "per_box": self.per_box,
            "ratio_label": self.ratio_label,
            "source": self.source,
        }


def _first_qty(rx: re.Pattern[str], text: str) -> float | None:
    m = rx.search(text or "")
    if not m:
        return None
    return parse_pack_qty(m.group(1), m.group(2))


def parse_pack_units_from_name(name: str) -> PackUnitPlan | None:
    """从商品名称解析多单位。解析不出返回 None。

    品名是提示；权威对照是管家婆「单位信息」：
    1包=N个、1箱=M个、1盘=R个。
    """
    text = normalize_fused_pn_qty((name or "").strip())
    if not text:
        return None

    per_r = _first_qty(_RE_R, text)
    per_d = _first_qty(_RE_D, text)
    per_x = _first_qty(_RE_X, text)

    # 端子优先：有 /R → 盘
    if per_r and per_r > 0:
        if per_x and per_x > 0:
            if per_x + 1e-9 < per_r:
                return None
            reels = per_x / per_r
            ratio = f"箱/盘/个=1/{reels:g}/{per_x:g}"
            units = (
                ("个", 1.0, True),
                ("盘", float(per_r), False),
                ("箱", float(per_x), False),
            )
            return PackUnitPlan(
                kind="terminal",
                base_unit="个",
                units=units,
                per_reel=float(per_r),
                per_box=float(per_x),
                ratio_label=ratio,
                source=text,
            )
        units = (("个", 1.0, True), ("盘", float(per_r), False))
        return PackUnitPlan(
            kind="terminal",
            base_unit="个",
            units=units,
            per_reel=float(per_r),
            ratio_label=f"盘/个=1/{per_r:g}",
            source=text,
        )

    # 胶壳等：/D → 包（管家婆辅助单位名），/X → 箱
    if (per_d and per_d > 0) or (per_x and per_x > 0):
        if per_d and per_x and per_d > 0 and per_x > 0:
            if per_x + 1e-9 < per_d:
                return None
            packs = per_x / per_d
            ratio = f"箱/包/个=1/{packs:g}/{per_x:g}"
            units = (
                ("个", 1.0, True),
                ("包", float(per_d), False),
                ("箱", float(per_x), False),
            )
            return PackUnitPlan(
                kind="housing",
                base_unit="个",
                units=units,
                per_pack=float(per_d),
                per_box=float(per_x),
                ratio_label=ratio,
                source=text,
            )
        if per_d and per_d > 0:
            units = (("个", 1.0, True), ("包", float(per_d), False))
            return PackUnitPlan(
                kind="housing",
                base_unit="个",
                units=units,
                per_pack=float(per_d),
                ratio_label=f"包/个=1/{per_d:g}",
                source=text,
            )
        units = (("个", 1.0, True), ("箱", float(per_x), False))  # type: ignore[arg-type]
        return PackUnitPlan(
            kind="housing",
            base_unit="个",
            units=units,
            per_box=float(per_x),  # type: ignore[arg-type]
            ratio_label=f"箱/个=1/{float(per_x):g}",
            source=text,
        )

    return None


def suggest_piece_cost(
    cost: float,
    price: float,
    plan: PackUnitPlan,
    *,
    max_pack_multiple: float = 5.0,
) -> tuple[float, str]:
    """若 cost 像「按箱/盘/包计价」而基本单位是个，折成单件成本。

    典型：cost=2496、price=0.06、箱=52000 → 0.048/个。
    管家婆成本价本身按 PCS（如 0.6973元/个）则不改。
    """
    cost = float(cost or 0)
    price = float(price or 0)
    if cost <= 0:
        return cost, "cost_empty"
    if price > 0 and cost <= price * max_pack_multiple:
        return cost, "already_piece_vs_price"
    if price <= 0 and cost < 1.0:
        return cost, "already_small"

    pack_rates = [(n, float(r)) for n, r, is_base in plan.units if (not is_base) and r > 1.0001]
    if not pack_rates:
        return cost, "no_pack_rate"

    candidates: list[tuple[float, float, str, float]] = []
    for name, rate in pack_rates:
        piece = cost / rate
        if piece <= 0:
            continue
        if price > 0:
            if piece > price * max_pack_multiple:
                continue
            if piece < price * 0.01:
                continue
            score = abs(piece - price * 0.7)
        else:
            if piece >= cost * 0.5:
                continue
            score = piece
        candidates.append((score, piece, name, rate))
    if not candidates:
        return cost, "no_sane_fold"
    candidates.sort(key=lambda x: x[0])
    _score, piece, uname, rate = candidates[0]
    return round(piece, 6), f"fold_by_{uname}_rate_{rate:g}"
