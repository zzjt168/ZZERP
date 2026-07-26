"""管家婆 iShop 客户/供应商分类 SSOT（网页截图 2026-07-26）。

精髓：树形分类档案（一级 + 下级），不是从备注里「猜」出来的汇总表。
UI：＋新增一级分类 · 清空分类 · 按名称搜索 · 拖拽排序 · 新增下级 · 更多(改名/删除/上移下移)。
「未分类」系统保留，不可删。
"""
from __future__ import annotations

from typing import Any

# 客户分类（截图顺序）
GJP_CUSTOMER_CLASSES: list[tuple[str, str | None]] = [
    ("C类(小钓鱼客户)", None),
    ("A类(可走账期，账期风险业务全担)", None),
    ("未分类", None),
    ("B类(小贸易商)", None),
]

# 供应商分类（截图顺序）
GJP_SUPPLIER_CLASSES: list[tuple[str, str | None]] = [
    ("02.备选供应商", None),
    ("03.高频供应商", None),
    ("永嘉县国明橡塑防水塞", None),
    ("未分类", None),
    ("设备类", None),
    ("绣花/纺织类供应商", None),
    ("帽子包装盒", None),
]


def _rows_from_pairs(kind: str, pairs: list[tuple[str, str | None]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for i, (name, parent_name) in enumerate(pairs, start=1):
        system = name == "未分类"
        rows.append(
            {
                "id": f"pc_{kind}_{i:03d}",
                "name": name,
                "parent_id": "",  # filled below if parent_name
                "parent_name": parent_name or "",
                "sort": i,
                "system": system,
                "source": "guanjiapo",
            }
        )
    # resolve parent ids by name (currently all top-level)
    by_name = {r["name"]: r["id"] for r in rows}
    for r in rows:
        pn = r.pop("parent_name", "") or ""
        if pn and pn in by_name:
            r["parent_id"] = by_name[pn]
        else:
            r["parent_id"] = ""
    return rows


def gjp_customer_class_rows() -> list[dict[str, Any]]:
    return _rows_from_pairs("customer", GJP_CUSTOMER_CLASSES)


def gjp_supplier_class_rows() -> list[dict[str, Any]]:
    return _rows_from_pairs("supplier", GJP_SUPPLIER_CLASSES)


def gjp_partner_class_rows(kind: str) -> list[dict[str, Any]]:
    kind = "supplier" if kind == "supplier" else "customer"
    return gjp_supplier_class_rows() if kind == "supplier" else gjp_customer_class_rows()
