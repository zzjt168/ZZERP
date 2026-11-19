"""经营日报数据包（必做包 X）：销售额 / 收款 / 库存告警聚合。

供推送或 L3 消费；与包 E ``biz_daily``（含应收结余+叙事骨架）区分：
本包聚焦 **销售额 + 收款 + 库存告警清单** 确定性数据包。
金额单位：分；旁路只读；无真实密钥。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Protocol, Sequence
from zoneinfo import ZoneInfo

from zzgate.core.config import DEFAULT_SYNC_TIMEZONE

__all__ = [
    "BizDailyPack",
    "MemoryBizDailyPackSource",
    "PaymentDaySample",
    "SalesDaySample",
    "StockAlertSample",
    "build_biz_daily_pack",
]


def utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class SalesDaySample:
    tenant_id: str
    biz_date: date
    sales_fen: int = 0
    doc_count: int = 0
    qty_sum: float = 0.0


@dataclass
class PaymentDaySample:
    """当日收款（核销/到账）样本。"""

    tenant_id: str
    biz_date: date
    receipts_fen: int = 0
    receipt_count: int = 0


@dataclass
class StockAlertSample:
    tenant_id: str
    sku_code: str
    warehouse_code: str = "MAIN"
    qty_on_hand: float = 0.0
    safety_qty: float = 0.0
    qty_short: float = 0.0
    alert_kind: str = "stock.low"

    def as_dict(self) -> dict[str, Any]:
        return {
            "sku_code": self.sku_code,
            "warehouse_code": self.warehouse_code,
            "qty_on_hand": self.qty_on_hand,
            "safety_qty": self.safety_qty,
            "qty_short": self.qty_short,
            "alert_kind": self.alert_kind,
        }


class BizDailyPackSource(Protocol):
    def sales_for(self, tenant_id: str, report_date: date) -> SalesDaySample | None: ...

    def receipts_for(
        self, tenant_id: str, report_date: date
    ) -> PaymentDaySample | None: ...

    def stock_alerts_for(self, tenant_id: str) -> Sequence[StockAlertSample]: ...


@dataclass
class MemoryBizDailyPackSource:
    """进程内确定性源（单测 / 无 PG）。"""

    sales: list[SalesDaySample] = field(default_factory=list)
    payments: list[PaymentDaySample] = field(default_factory=list)
    stock_alerts: list[StockAlertSample] = field(default_factory=list)

    def sales_for(self, tenant_id: str, report_date: date) -> SalesDaySample | None:
        matched = [
            s
            for s in self.sales
            if s.tenant_id == tenant_id and s.biz_date == report_date
        ]
        if not matched:
            return None
        return SalesDaySample(
            tenant_id=tenant_id,
            biz_date=report_date,
            sales_fen=sum(s.sales_fen for s in matched),
            doc_count=sum(s.doc_count for s in matched),
            qty_sum=sum(s.qty_sum for s in matched),
        )

    def receipts_for(
        self, tenant_id: str, report_date: date
    ) -> PaymentDaySample | None:
        matched = [
            p
            for p in self.payments
            if p.tenant_id == tenant_id and p.biz_date == report_date
        ]
        if not matched:
            return None
        return PaymentDaySample(
            tenant_id=tenant_id,
            biz_date=report_date,
            receipts_fen=sum(p.receipts_fen for p in matched),
            receipt_count=sum(p.receipt_count for p in matched),
        )

    def stock_alerts_for(self, tenant_id: str) -> Sequence[StockAlertSample]:
        return [a for a in self.stock_alerts if a.tenant_id == tenant_id]


@dataclass
class BizDailyPack:
    tenant_id: str
    report_date: str
    sales_fen: int
    sales_doc_count: int
    sales_qty_sum: float
    receipts_fen: int
    receipt_count: int
    stock_alert_count: int
    stock_alerts: list[dict[str, Any]]
    generated_at: str
    pack_kind: str = "biz_daily_pack"
    amounts_unit: str = "fen"

    def as_dict(self) -> dict[str, Any]:
        return {
            "pack_kind": self.pack_kind,
            "tenant_id": self.tenant_id,
            "report_date": self.report_date,
            "sales_fen": self.sales_fen,
            "sales_doc_count": self.sales_doc_count,
            "sales_qty_sum": self.sales_qty_sum,
            "receipts_fen": self.receipts_fen,
            "receipt_count": self.receipt_count,
            "stock_alert_count": self.stock_alert_count,
            "stock_alerts": list(self.stock_alerts),
            "generated_at": self.generated_at,
            "amounts_unit": self.amounts_unit,
            "consumers": ["push", "L3"],
        }


def _as_date(value: date | str | None, *, timezone_name: str) -> date:
    if value is None:
        tz = ZoneInfo(timezone_name)
        return datetime.now(tz).date() - timedelta(days=1)
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value)[:10])


def build_biz_daily_pack(
    *,
    tenant_id: str,
    source: BizDailyPackSource,
    report_date: date | str | None = None,
    timezone_name: str = DEFAULT_SYNC_TIMEZONE,
    now: datetime | None = None,
    alert_limit: int = 50,
) -> BizDailyPack:
    day = _as_date(report_date, timezone_name=timezone_name)
    sales = source.sales_for(tenant_id, day)
    pay = source.receipts_for(tenant_id, day)
    alerts = list(source.stock_alerts_for(tenant_id))[: max(0, alert_limit)]
    return BizDailyPack(
        tenant_id=tenant_id,
        report_date=day.isoformat(),
        sales_fen=int(sales.sales_fen if sales else 0),
        sales_doc_count=int(sales.doc_count if sales else 0),
        sales_qty_sum=float(sales.qty_sum if sales else 0.0),
        receipts_fen=int(pay.receipts_fen if pay else 0),
        receipt_count=int(pay.receipt_count if pay else 0),
        stock_alert_count=len(alerts),
        stock_alerts=[a.as_dict() for a in alerts],
        generated_at=utc_now_iso(now),
    )


def demo_pack_source(*, tenant_id: str = "t1", report_date: date | None = None) -> MemoryBizDailyPackSource:
    """虚构演示数据包源（无真实客户）。"""
    day = report_date or date(2026, 11, 18)
    return MemoryBizDailyPackSource(
        sales=[
            SalesDaySample(
                tenant_id=tenant_id,
                biz_date=day,
                sales_fen=25600,
                doc_count=4,
                qty_sum=18.0,
            )
        ],
        payments=[
            PaymentDaySample(
                tenant_id=tenant_id,
                biz_date=day,
                receipts_fen=12000,
                receipt_count=2,
            )
        ],
        stock_alerts=[
            StockAlertSample(
                tenant_id=tenant_id,
                sku_code="DEMO-SKU-001",
                warehouse_code="MAIN",
                qty_on_hand=3.0,
                safety_qty=20.0,
                qty_short=17.0,
            ),
            StockAlertSample(
                tenant_id=tenant_id,
                sku_code="DEMO-SKU-002",
                warehouse_code="MAIN",
                qty_on_hand=1.0,
                safety_qty=10.0,
                qty_short=9.0,
            ),
        ],
    )
