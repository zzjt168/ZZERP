"""ERP 席位降本估算报告（必做包 AB）。

口径（估算，非 ERP 计费 API）：
- 原方案：全员 ``original_seats`` 席 × 年单价
- 泽众方案：一线录入 ``frontline_seats``（建议 1–3）席 × 年单价
  + 泽众年费（监管账号在泽众侧无限，不计入 ERP 席）
- 差额字段一律带 ``estimate_`` / ``is_estimate``，不假装已对接计费接口

旁路只读；金额按分；无真实密钥。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

__all__ = [
    "DEFAULT_FRONTLINE_SEATS",
    "DEFAULT_ORIGINAL_SEATS",
    "DEFAULT_SEAT_ANNUAL_FEN",
    "DEFAULT_ZZ_ANNUAL_FEE_FEN",
    "SeatSavingsReport",
    "build_seat_savings",
]

# 演示默认：50 人公司全员开席 vs 一线 2 席 + 泽众监管
DEFAULT_ORIGINAL_SEATS = 50
DEFAULT_FRONTLINE_SEATS = 2
DEFAULT_SEAT_ANNUAL_FEN = 120_000  # 1,200.00 元/席/年（演示单价）
DEFAULT_ZZ_ANNUAL_FEE_FEN = 360_000  # 3,600.00 元/年（演示泽众订阅）


@dataclass(frozen=True)
class SeatSavingsReport:
    original_seats: int
    frontline_seats: int
    seat_annual_price_fen: int
    zz_annual_fee_fen: int
    estimate_original_annual_fen: int
    estimate_frontline_annual_fen: int
    estimate_zezong_total_annual_fen: int
    estimate_savings_fen: int
    estimate_savings_bps: int
    unlimited_supervise_note: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "seat_savings",
            "is_estimate": True,
            "amounts_unit": "fen",
            "readonly": True,
            "original_seats": self.original_seats,
            "frontline_seats": self.frontline_seats,
            "seat_annual_price_fen": self.seat_annual_price_fen,
            "zz_annual_fee_fen": self.zz_annual_fee_fen,
            "estimate_original_annual_fen": self.estimate_original_annual_fen,
            "estimate_frontline_annual_fen": self.estimate_frontline_annual_fen,
            "estimate_zezong_total_annual_fen": self.estimate_zezong_total_annual_fen,
            "estimate_savings_fen": self.estimate_savings_fen,
            "estimate_savings_bps": self.estimate_savings_bps,
            "unlimited_supervise_accounts": True,
            "unlimited_supervise_note": self.unlimited_supervise_note,
            "billing_api_connected": False,
            "note": (
                "估算报告：按可配置席位数与年单价粗算；"
                "未对接 ERP 计费 API；监管账号在泽众侧无限开，不计入 ERP 录入席"
            ),
        }


def build_seat_savings(
    *,
    original_seats: int = DEFAULT_ORIGINAL_SEATS,
    frontline_seats: int = DEFAULT_FRONTLINE_SEATS,
    seat_annual_price_fen: int = DEFAULT_SEAT_ANNUAL_FEN,
    zz_annual_fee_fen: int = DEFAULT_ZZ_ANNUAL_FEE_FEN,
) -> SeatSavingsReport:
    """Build ERP seat cost savings estimate (configurable, not live billing)."""
    if original_seats < 1:
        raise ValueError("original_seats must be >= 1")
    if frontline_seats < 1:
        raise ValueError("frontline_seats must be >= 1")
    if frontline_seats > original_seats:
        raise ValueError("frontline_seats must be <= original_seats")
    if seat_annual_price_fen < 0:
        raise ValueError("seat_annual_price_fen must be >= 0")
    if zz_annual_fee_fen < 0:
        raise ValueError("zz_annual_fee_fen must be >= 0")

    original_annual = int(original_seats) * int(seat_annual_price_fen)
    frontline_annual = int(frontline_seats) * int(seat_annual_price_fen)
    zezong_total = frontline_annual + int(zz_annual_fee_fen)
    savings = original_annual - zezong_total
    if original_annual > 0:
        savings_bps = int(round(savings * 10000 / original_annual))
    else:
        savings_bps = 0

    return SeatSavingsReport(
        original_seats=int(original_seats),
        frontline_seats=int(frontline_seats),
        seat_annual_price_fen=int(seat_annual_price_fen),
        zz_annual_fee_fen=int(zz_annual_fee_fen),
        estimate_original_annual_fen=original_annual,
        estimate_frontline_annual_fen=frontline_annual,
        estimate_zezong_total_annual_fen=zezong_total,
        estimate_savings_fen=savings,
        estimate_savings_bps=savings_bps,
        unlimited_supervise_note=(
            "管理层在泽众AI开无限监管账户（只监管指导，不录入原 ERP）；"
            "一线仅保留少量 ERP 录入席"
        ),
    )
