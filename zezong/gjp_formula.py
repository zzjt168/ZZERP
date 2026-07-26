"""管家婆金额公式（与 docs/gjp-learning/FORMULA_SSOT.md 一致）。"""
from __future__ import annotations

from typing import Any


def discount_price(price: float, discount: float) -> float:
    """折后单价 = 折前单价 × 折扣系数。"""
    return float(price) * float(discount)


def line_amount(qty: float, price: float, discount: float = 1.0, *, total: float | None = None) -> float:
    """行金额：有权威 Total 用 Total，否则 数量 × 折后单价。"""
    if total is not None:
        return float(total)
    return float(qty) * discount_price(price, discount)


def line_from_gjp_goods(g: dict[str, Any]) -> dict[str, Any]:
    price = float(g.get("Price") or 0)
    discount = float(g.get("Discount") if g.get("Discount") is not None else 1)
    dprice = float(g.get("DiscountPrice") if g.get("DiscountPrice") is not None else discount_price(price, discount))
    qty = float(g.get("Qty") or 0)
    total = g.get("Total")
    return {
        "sku": str(g.get("GoodsCode") or g.get("BarCode") or "").strip(),
        "product_name": str(g.get("GoodsName") or "").strip() or "商品",
        "unit": str(g.get("sku2") or g.get("GoodsUnit") or "PCS"),
        "qty": qty,
        "book_qty": float(g.get("StockQty") if g.get("StockQty") is not None else g.get("book_qty") or 0),
        "price": price,
        "discount": discount,
        "discount_price": dprice,
        "amount": line_amount(qty, price, discount, total=float(total) if total is not None else None),
        "cost_price": float(g.get("CostPrice") or 0),
        "cost_total": float(g.get("CostTotal") if g.get("CostTotal") is not None else 0),
        "ref_doc_no": str(g.get("OBillNO") or "").strip(),
        "note": str(g.get("GoodsRemarks") or g.get("Remarks") or "").strip(),
    }


def home_kpi(income: float, cost_total: float, expense: float) -> float:
    """首页利润 = 收入 − 销售成本 − 费用。"""
    return float(income) - float(cost_total) - float(expense)
