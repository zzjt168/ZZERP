"""老板一页经营日报（必做包 AD）：销/收/欠/库存告警 + 席位降本摘要。

复用只读仓聚合；席位降本摘要复用包 AB ``seat_savings`` 估算结构（摘要字段）。
旁路只读。
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from zzgate.services.mobile_home_card import (
    build_mobile_home_card_from_store,
)
from zzgate.services.seat_savings import (
    DEFAULT_FRONTLINE_SEATS,
    DEFAULT_ORIGINAL_SEATS,
    DEFAULT_SEAT_ANNUAL_FEN,
    DEFAULT_ZZ_ANNUAL_FEE_FEN,
    build_seat_savings,
)
from zzgate.services.stock_low import find_low_stock

__all__ = [
    "DEFAULT_ERP_SEATS_BEFORE",
    "DEFAULT_ERP_ENTRY_SEATS_AFTER",
    "DEFAULT_SEAT_PRICE_FEN_PER_YEAR",
    "estimate_seat_savings",
    "build_boss_daily",
    "build_boss_daily_from_store",
]

# 兼容 AD 入参命名；默认对齐包 AB
DEFAULT_ERP_SEATS_BEFORE = DEFAULT_ORIGINAL_SEATS
DEFAULT_ERP_ENTRY_SEATS_AFTER = DEFAULT_FRONTLINE_SEATS
DEFAULT_SEAT_PRICE_FEN_PER_YEAR = DEFAULT_SEAT_ANNUAL_FEN


def utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def estimate_seat_savings(
    *,
    erp_seats_before: int = DEFAULT_ERP_SEATS_BEFORE,
    erp_entry_seats_after: int = DEFAULT_ERP_ENTRY_SEATS_AFTER,
    seat_price_fen_per_year: int = DEFAULT_SEAT_PRICE_FEN_PER_YEAR,
    zz_annual_fee_fen: int = DEFAULT_ZZ_ANNUAL_FEE_FEN,
    supervise_accounts_unlimited: bool = True,
) -> dict[str, Any]:
    """席位降本摘要条：复用包 AB 估算，压成日报摘要字段。"""
    full = build_seat_savings(
        original_seats=erp_seats_before,
        frontline_seats=erp_entry_seats_after,
        seat_annual_price_fen=seat_price_fen_per_year,
        zz_annual_fee_fen=zz_annual_fee_fen,
    ).as_dict()
    return {
        "estimate": True,
        "is_estimate": True,
        "erp_seats_before": full["original_seats"],
        "erp_entry_seats_after": full["frontline_seats"],
        "seats_saved": int(full["original_seats"]) - int(full["frontline_seats"]),
        "seat_price_fen_per_year": full["seat_annual_price_fen"],
        "zz_annual_fee_fen": full["zz_annual_fee_fen"],
        "annual_savings_fen_estimate": full["estimate_savings_fen"],
        "estimate_savings_bps": full["estimate_savings_bps"],
        "supervise_accounts_unlimited": bool(
            supervise_accounts_unlimited and full.get("unlimited_supervise_accounts", True)
        ),
        "billing_api_connected": False,
        "amounts_unit": "fen",
        "note": "席位降本摘要（包 AB 估算结构）；非 ERP 计费 API；一线录入席 + 泽众无限监管",
        "source_report": "seat_savings",
    }


def build_boss_daily(
    *,
    tenant_id: str,
    as_of: date,
    sales_fen: int,
    sales_doc_count: int,
    receipts_fen: int,
    ar_fen: int,
    stock_alerts: list[dict[str, Any]],
    seat_savings: dict[str, Any] | None = None,
    now: datetime | None = None,
    alert_limit: int = 5,
) -> dict[str, Any]:
    alerts = list(stock_alerts)[: max(0, int(alert_limit))]
    savings = seat_savings or estimate_seat_savings()
    return {
        "report": "boss_daily",
        "tenant_id": str(tenant_id),
        "as_of_date": as_of.isoformat(),
        "sales_fen": int(sales_fen),
        "sales_doc_count": int(sales_doc_count),
        "receipts_fen": int(receipts_fen),
        "ar_fen": int(ar_fen),
        "stock_alert_count": len(stock_alerts),
        "stock_alerts": alerts,
        "seat_savings": savings,
        "amounts_unit": "fen",
        "generated_at": utc_now_iso(now),
        "note": "老板一页经营日报：销/收/欠/库存告警 + 席位降本摘要；旁路只读",
        "readonly": True,
    }


def build_boss_daily_from_store(
    store: Any,
    *,
    as_of: date | None = None,
    alert_limit: int = 5,
    erp_seats_before: int = DEFAULT_ERP_SEATS_BEFORE,
    erp_entry_seats_after: int = DEFAULT_ERP_ENTRY_SEATS_AFTER,
    seat_price_fen_per_year: int = DEFAULT_SEAT_PRICE_FEN_PER_YEAR,
    zz_annual_fee_fen: int = DEFAULT_ZZ_ANNUAL_FEE_FEN,
    now: datetime | None = None,
) -> dict[str, Any]:
    card = build_mobile_home_card_from_store(
        store,
        as_of=as_of,
        alert_limit=alert_limit,
        now=now,
    )
    low = find_low_stock(store.stock())
    alerts = [row.as_payload() for row in low]
    savings = estimate_seat_savings(
        erp_seats_before=erp_seats_before,
        erp_entry_seats_after=erp_entry_seats_after,
        seat_price_fen_per_year=seat_price_fen_per_year,
        zz_annual_fee_fen=zz_annual_fee_fen,
    )
    return build_boss_daily(
        tenant_id=str(store.tenant_id),
        as_of=date.fromisoformat(card["as_of_date"]),
        sales_fen=int(card["sales_fen"]),
        sales_doc_count=int(card["sales_doc_count"]),
        receipts_fen=int(card["receipts_fen"]),
        ar_fen=int(card["ar_fen"]),
        stock_alerts=alerts,
        seat_savings=savings,
        now=now,
        alert_limit=alert_limit,
    )
