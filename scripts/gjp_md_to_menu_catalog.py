#!/usr/bin/env python3
"""把 crawl4ai 的 ~180 份 md + Vue 路由表 → 菜单/页面 catalog JSON。

用途：
- 给 AI / 侧栏一次性生成「页面清单 + 路由 + 参考 md」
- md 只当数据字典；布局以 HTML 骨架为准（见 gjp_capture_page_html.py）

输出（默认写资料库，不进 Git）：
  _系统/gjp-learning/crawl4ai/MENU_CATALOG.json
  docs/gjp-learning/MENU_CATALOG.json（仓库内轻量副本，便于对照）
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_CRAWL = Path(
    "/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai"
)
REPO_COPY = Path(__file__).resolve().parents[1] / "docs" / "gjp-learning" / "MENU_CATALOG.json"

SKIP_STEMS = {
    "README",
    "INDEX",
    "ROUTE_MAP_CONFIRMED",
    "batch_crawl_reports",
}

# stem → 管家婆路由（启发式；可被 md 内 - URL: 覆盖）
STEM_ROUTE_HINTS: dict[str, str] = {
    "workSpace_全菜单": "#/workSpace",
    "businessOverview": "#/businessOverview/0",
    "sell_order_list": "#/sell/order/list",
    "sell_bill_list": "#/sell/bill/list",
    "purchase_order_list": "#/purchase/order/list",
    "purchase_bill_list": "#/purchase/list",
    "received_list": "#/received/list",
    "payment_list": "#/payment/list",
    "goods_list": "#/goods/list",
    "inventory_search": "#/inventory/search/0",
    "sell_analysis_deep": "#/sell/analysis/0",
    "sell_daily_deep": "#/sell/report/every/0",
    "sell_ranking_deep": "#/sell/ranking",
    "sell_detail_deep": "#/sell/detail/0",
    "profit_statement_deep": "#/new/operation/situation/0",
    "balance_sheet_deep": "#/balance/sheet",
    "cashflow_statement_deep": "#/account/expenditure/analysis",
    "customer_analysis_deep": "#/customer/sale/analysis",
    "purchase_analysis_deep": "#/purchase/analysis",
    "overdue_arap_deep": "#/overdue/arap",
    "salesperson_performance_deep": "#/sell/staff/achievement",
}

BUTTON_PAT = re.compile(
    r"(新增|编辑|删除|过账|撤回|筛选|重置|刷新|导出|打印|分享|更多|"
    r"高级查询|收起|批量操作|强制完成|强制删除|复制单据|"
    r"生成销售单|生成进货单|列表自定义|还原默认)"
)
HEADER_LINE_PAT = re.compile(r"^[\w\u4e00-\u9fff（）()/%\.]+(?:\s*\|\s*[\w\u4e00-\u9fff（）()/%\.]+)+$")
URL_PAT = re.compile(r"https?://[^\s`]+graspishop[^\s`]*", re.I)
HASH_ROUTE_PAT = re.compile(r"#/[A-Za-z0-9_\-./:]+")
TITLE_PAT = re.compile(r"^#\s+(.+)$", re.M)


def _read_json(path: Path) -> Any:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _guess_module(stem: str, route: str) -> str:
    s = (stem + " " + route).lower()
    rules = [
        ("sell|sale|客户对账|收款", "销售"),
        ("purchase|buy|进货|付款|supplier", "进货"),
        ("goods|package|barcode|配码|商品", "商品"),
        ("customer|supplier|客户|供应商", "客户"),
        ("inventory|stock|移仓|盘点|库存", "库存"),
        ("balance|profit|cashflow|acc|财务|凭证|费用|收入", "财务"),
        ("report|analysis|daily|ranking|明细|报表", "报表"),
        ("online|mall|网店|抖音", "网店"),
        ("sms|短信", "短信"),
        ("member|会员", "会员"),
        ("assembly|组装", "组装"),
        ("dossier|档案|warehouse|科目", "档案"),
        ("operator|staff|salesperson|员工|业务员|岗位", "员工"),
        ("setting|设置", "设置"),
        ("service|服务", "服务"),
        ("overview|workspace|概况|工作台", "概况"),
    ]
    for pat, name in rules:
        if re.search(pat, s, re.I):
            return name
    return "其他"


def _extract_md_signals(text: str) -> dict[str, Any]:
    title = ""
    m = TITLE_PAT.search(text)
    if m:
        title = m.group(1).strip()

    url = ""
    um = URL_PAT.search(text)
    if um:
        url = um.group(0).rstrip(")。,，")
    routes = sorted(set(HASH_ROUTE_PAT.findall(text)))
    # deep 文件常写 - URL: ...
    for line in text.splitlines()[:30]:
        if line.strip().startswith("- URL:"):
            url = line.split(":", 1)[1].strip().strip("`")
            routes = sorted(set(routes) | set(HASH_ROUTE_PAT.findall(url)))

    headers: list[str] = []
    for line in text.splitlines():
        line = line.strip().strip("`")
        if "|" in line and HEADER_LINE_PAT.match(line.replace(" ", "")):
            # normalize spaces around |
            cols = [c.strip() for c in line.split("|") if c.strip()]
            if 2 <= len(cols) <= 40 and any("\u4e00" <= ch <= "\u9fff" for c in cols for ch in c):
                headers.append(" | ".join(cols))
    # unique keep order
    seen: set[str] = set()
    uniq_headers: list[str] = []
    for h in headers:
        if h not in seen:
            seen.add(h)
            uniq_headers.append(h)

    buttons = sorted(set(BUTTON_PAT.findall(text)))
    return {
        "title": title,
        "url": url,
        "routes_in_md": routes[:20],
        "table_headers": uniq_headers[:8],
        "buttons_seen": buttons[:40],
    }


def _stem_to_route(stem: str, signals: dict[str, Any], route_by_name: dict[str, str]) -> str:
    if stem in STEM_ROUTE_HINTS:
        return STEM_ROUTE_HINTS[stem]
    if signals.get("url"):
        hs = HASH_ROUTE_PAT.findall(signals["url"])
        if hs:
            return hs[0]
    if signals.get("routes_in_md"):
        return signals["routes_in_md"][0]
    # try match vue name / path fragment
    key = stem.replace("_deep", "").replace("_list", "").replace("-", "/")
    for name, path in route_by_name.items():
        if key.lower() in name.lower() or key.lower() in path.lower():
            return "#" + path if not path.startswith("#") else path
    # camelCase from stem
    return ""


def build_catalog(crawl_dir: Path) -> dict[str, Any]:
    crawl_dir = crawl_dir.resolve()
    index = _read_json(crawl_dir / "INDEX.json") or {}
    vue = _read_json(crawl_dir / "gjp_routes_vue_all.json") or {}
    biz = vue.get("biz") or []
    crawlable = vue.get("crawlable") or []
    base = vue.get("base") or "https://web.graspishop.com/"

    route_by_name: dict[str, str] = {}
    for r in biz + crawlable:
        path = str(r.get("path") or "")
        name = str(r.get("name") or "")
        if path:
            route_by_name[name or path] = path if path.startswith("/") else "/" + path

    pages_out: list[dict[str, Any]] = []
    md_files = sorted(crawl_dir.glob("*.md"))
    for md in md_files:
        stem = md.stem
        if stem in SKIP_STEMS or stem.startswith("batch_"):
            continue
        text = md.read_text(encoding="utf-8", errors="replace")
        signals = _extract_md_signals(text)
        route = _stem_to_route(stem, signals, route_by_name)
        title = signals["title"] or stem
        # 禁止把 SPA 当前页标题（如现金流量表）误当成全站默认
        POLLUTED_TITLES = {"现金流量表", "资产负债表", "概况", "管家婆iShop"}
        if title in POLLUTED_TITLES:
            title = stem
        # prefer Chinese title from vue if route matches
        for r in biz + crawlable:
            p = str(r.get("path") or "")
            if route and p and route.lstrip("#") == p.lstrip("#").replace(":id*", "0"):
                title = r.get("title") or title
                break
            if route and p and p.rstrip("/*") in route:
                title = r.get("title") or title

        is_deep = stem.endswith("_deep") or "_deep" in stem
        pages_out.append(
            {
                "id": stem,
                "title": title,
                "module": _guess_module(stem, route),
                "route": route,
                "full_url": (base.rstrip("/") + "/" + route.lstrip("#")) if route else "",
                "md_file": md.name,
                "md_bytes": md.stat().st_size,
                "is_deep": is_deep,
                "has_html_skeleton": (crawl_dir / "html-skeletons" / f"{stem}.html").exists(),
                "table_headers": signals["table_headers"],
                "buttons_seen": signals["buttons_seen"],
                "quality": "deep" if is_deep else ("rich" if md.stat().st_size > 15000 else "thin"),
            }
        )

    # menu tree from vue biz (lightweight for sidebar generation)
    menu_routes = [
        {
            "path": r.get("path"),
            "name": r.get("name"),
            "title": r.get("title") or r.get("name"),
            "module": _guess_module(str(r.get("name") or ""), str(r.get("path") or "")),
        }
        for r in biz
        if r.get("path")
    ]

    by_module: dict[str, list[str]] = {}
    for p in pages_out:
        by_module.setdefault(p["module"], []).append(p["id"])

    return {
        "schema": "gjp-menu-catalog-v1",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": str(crawl_dir),
        "note": "md=数据字典；1:1 布局请用 html-skeletons/*.html（gjp_capture_page_html.py）",
        "base": base,
        "stats": {
            "md_pages": len(pages_out),
            "deep_pages": sum(1 for p in pages_out if p["is_deep"]),
            "vue_routes": vue.get("count") or len(biz),
            "crawlable_routes": len(crawlable),
            "with_route": sum(1 for p in pages_out if p["route"]),
            "with_headers": sum(1 for p in pages_out if p["table_headers"]),
            "index_page_count": index.get("page_count"),
        },
        "modules": {k: sorted(v) for k, v in sorted(by_module.items())},
        "pages": pages_out,
        "vue_menu_routes": menu_routes,
        "priority_html_capture": [
            p["id"]
            for p in pages_out
            if p["id"]
            in {
                "sell_order_list",
                "purchase_order_list",
                "sell_bill_list",
                "purchase_bill_list",
                "goods_list",
                "businessOverview",
                "sell_analysis_deep",
                "salesperson_performance_deep",
                "received_list",
                "payment_list",
            }
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="crawl4ai md → MENU_CATALOG.json")
    ap.add_argument("--crawl-dir", type=Path, default=DEFAULT_CRAWL)
    ap.add_argument("--out", type=Path, default=None, help="输出路径（默认写 crawl 目录）")
    ap.add_argument("--no-repo-copy", action="store_true")
    args = ap.parse_args()

    catalog = build_catalog(args.crawl_dir)
    out = args.out or (args.crawl_dir / "MENU_CATALOG.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out} pages={catalog['stats']['md_pages']} deep={catalog['stats']['deep_pages']}")

    if not args.no_repo_copy:
        # 仓库副本：去掉超大 vue 全表，只留 stats+pages 摘要
        slim = {
            "schema": catalog["schema"],
            "generated_at": catalog["generated_at"],
            "source": catalog["source"],
            "note": catalog["note"],
            "stats": catalog["stats"],
            "modules": catalog["modules"],
            "priority_html_capture": catalog["priority_html_capture"],
            "pages": [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "module": p["module"],
                    "route": p["route"],
                    "md_file": p["md_file"],
                    "is_deep": p["is_deep"],
                    "quality": p["quality"],
                    "table_headers": p["table_headers"][:2],
                }
                for p in catalog["pages"]
            ],
        }
        REPO_COPY.parent.mkdir(parents=True, exist_ok=True)
        REPO_COPY.write_text(json.dumps(slim, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote slim {REPO_COPY}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
