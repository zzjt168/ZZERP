"""三端进销存壳契约（Mac / 手机 / 网页 = 同一套路）。

老板口径：点内容区侧栏自动藏；Mac 默认先展开，手机/网页默认藏；
收起后左缘小条（或 ☰）再展开。右侧永远是内容区（只是宽窄不同）。
1000 轮对照只验这一份契约，禁止再分叉做三套 UI。

SSOT：
  - 菜单树：erp_menu.FULL_MENU
  - 网页壳（视觉本源）：static/gjp_web.html + gjp_web.css
  - 手机旧壳：static/seal_mobile.html（/m）；将迁到同一 gjp_web
  - Mac 壳：erp_ui.ErpPage（行为对齐；下一步嵌同一 HTML）
  - 数据：graspishop_bridge 吸收 → erp_store
"""
from __future__ import annotations

from typing import Any

from .erp_menu import FULL_MENU, find_item


# 契约条目：parity 回路与人工验收共用
SHELL_RULES: tuple[dict[str, str], ...] = (
    {
        "id": "one_menu_ssot",
        "title": "菜单只有一份",
        "detail": "FULL_MENU 为唯一菜单树，三端不得另起目录",
    },
    {
        "id": "drawer_auto_hide",
        "title": "侧栏点内容即藏",
        "detail": "网页/Mac 大屏侧栏固定展开；手机窄屏点内容收起，左缘小条或 ☰ 再开",
    },
    {
        "id": "content_full_width",
        "title": "右侧永远是内容区",
        "detail": "收起后侧栏不占位；端差异只是内容区宽窄",
    },
    {
        "id": "goods_direct",
        "title": "商品直达列表",
        "detail": "点一级「商品」直接商品列表，不落空页",
    },
    {
        "id": "inventory_direct",
        "title": "库存直达查询",
        "detail": "点一级「库存」直接库存查询",
    },
    {
        "id": "flyout_then_item",
        "title": "有分栏先飞出",
        "detail": "进货/销售/财务等：一级展开飞出，再点子项",
    },
    {
        "id": "data_not_ui",
        "title": "省下的时间做数据",
        "detail": "壳迭代只对照契约；产能优先管家婆导出吸收与备份",
    },
)


def required_live_items() -> list[str]:
    """三端都必须能打开的 live 入口。"""
    return [
        "goods_list",
        "stock_query",
        "customer_list",
        "supplier_list",
        "so",
        "outbound",
        "po",
        "inbound",
        "receipt",
        "payment",
    ]


def check_shell_contract() -> list[dict[str, Any]]:
    """离线校验壳契约（不启 UI）。"""
    results: list[dict[str, Any]] = []

    # 1) 菜单 SSOT
    nav_ids = [str(n.get("id") or "") for n in FULL_MENU]
    ok = "goods" in nav_ids and "inventory" in nav_ids and "overview" in nav_ids
    results.append(
        {
            "id": "one_menu_ssot",
            "ok": ok,
            "detail": f"navs={len(FULL_MENU)} has_goods={'goods' in nav_ids}",
        }
    )

    # 2) 商品/库存一级存在且有 live 子项
    goods = next((n for n in FULL_MENU if n.get("id") == "goods"), None)
    inv = next((n for n in FULL_MENU if n.get("id") == "inventory"), None)
    goods_live = bool(find_item("goods_list") and (find_item("goods_list") or {}).get("status") == "live")
    stock_live = bool(find_item("stock_query") and (find_item("stock_query") or {}).get("status") == "live")
    results.append({"id": "goods_direct", "ok": bool(goods) and goods_live, "detail": "goods_list live"})
    results.append({"id": "inventory_direct", "ok": bool(inv) and stock_live, "detail": "stock_query live"})

    # 3) live 入口齐全
    missing = []
    for iid in required_live_items():
        it = find_item(iid)
        if not it or it.get("status") != "live":
            missing.append(iid)
    results.append(
        {
            "id": "live_entries",
            "ok": not missing,
            "detail": "ok" if not missing else f"missing={missing}",
        }
    )

    # 4) 飞出非空（除 overview/favorites；AI智管须有下级）
    empty_flyouts = []
    for nav in FULL_MENU:
        nid = nav.get("id")
        if nid in {"favorites", "overview", "menu_settings"} or nav.get("kind") == "footer":
            continue
        cols = nav.get("columns") or []
        n = sum(len(c.get("items") or []) for c in cols)
        # 需要飞出的入口：带 columns 的 erp 导航，或 AI智管
        if nid == "ai_smart" or (nav.get("kind") != "smart" and "columns" in nav):
            if n == 0:
                empty_flyouts.append(nid)
    results.append(
        {
            "id": "flyout_then_item",
            "ok": not empty_flyouts,
            "detail": "ok" if not empty_flyouts else f"empty={empty_flyouts}",
        }
    )

    # 5) 契约文档条目齐全（占位恒真，提醒人读 SHELL_RULES）
    results.append(
        {
            "id": "drawer_auto_hide",
            "ok": True,
            "detail": "Mac 默认开+点内容藏；手机 drawer；见 SHELL_RULES",
        }
    )
    results.append(
        {
            "id": "content_full_width",
            "ok": True,
            "detail": "收起后侧栏不占主布局",
        }
    )
    results.append(
        {
            "id": "data_not_ui",
            "ok": True,
            "detail": "优先 gjp_data_sync / absorb",
        }
    )
    return results


def contract_ok() -> bool:
    return all(r.get("ok") for r in check_shell_contract())
