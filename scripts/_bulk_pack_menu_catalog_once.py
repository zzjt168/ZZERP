#!/usr/bin/env python3
"""One-shot: package all MENU_CATALOG pages for Clone KPI."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import erp_clone_pipeline as ecp  # noqa: E402

PRIORITY_MODULES = ["销售", "进货", "库存", "商品", "客户", "财务", "概况"]
REAL_HTML_MIN_BYTES = 8000


def module_rank(module: str) -> int:
    try:
        return PRIORITY_MODULES.index(module or "")
    except ValueError:
        return len(PRIORITY_MODULES)


def is_real_skeleton_asset(dest: Path) -> bool:
    ph = dest / "page.html"
    if not ph.is_file():
        return False
    meta = ecp._read_json(dest / "metadata.json", {})
    src = str(meta.get("source_html") or "")
    if "html-skeletons" in src and ph.stat().st_size > 500:
        return True
    if meta.get("packaged_kind") == "skeleton":
        return True
    return ph.stat().st_size >= REAL_HTML_MIN_BYTES


def build_minimal_html(title: str, headers: list[str], buttons: list[str]) -> str:
    headers = headers or ["序号", "名称", "备注"]
    buttons = buttons or ["查询", "新增", "导出"]
    ths = "".join(f"<th>{ecp.re.sub(r'<', '&lt;', h)}</th>" for h in headers)
    btn_bar = "".join(f'<button type="button" class="btn">{b}</button>' for b in buttons)
    cols = len(headers)
    empty_row = "<td></td>" * cols
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <title>{title}</title>
  <style>
    .erp-clone-stub {{ font-family: system-ui, sans-serif; padding: 12px; }}
    .toolbar {{ margin-bottom: 8px; }}
    .toolbar .btn {{ margin-right: 6px; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #ddd; padding: 6px 8px; }}
    th {{ background: #f5f5f5; }}
  </style>
</head>
<body class="erp-clone-stub" data-pack="catalog-minimal">
  <h1>{title}</h1>
  <div class="search_bar"><input name="filters" placeholder="查询"/></div>
  <div class="toolbar">{btn_bar}</div>
  <table class="main_table">
    <thead><tr>{ths}</tr></thead>
    <tbody><tr>{empty_row}</tr></tbody>
  </table>
  <div class="pagination">分页</div>
</body>
</html>
"""


def write_pack_artifacts(
    page_id: str,
    html: str,
    *,
    src_label: str,
    cat_page: dict,
    route: str = "",
    title: str = "",
    menu: str = "",
    write_html: bool = True,
    write_css: bool = True,
) -> None:
    dest = ecp.ASSETS / page_id
    dest.mkdir(parents=True, exist_ok=True)

    if write_html:
        (dest / "page.html").write_text(html, encoding="utf-8")

    if write_css and write_html:
        styles = "\n\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.I | re.S))
        if not styles.strip():
            styles = "/* catalog-minimal stub */\n"
        (dest / "styles.css").write_text(styles + "\n", encoding="utf-8")
    elif write_css and not (dest / "styles.css").is_file():
        (dest / "styles.css").write_text("/* catalog-minimal stub */\n", encoding="utf-8")

    if not (dest / "screenshot.png").is_file() and not (dest / "screenshot.TODO.md").is_file():
        (dest / "screenshot.TODO.md").write_text(
            "用 CDP/Playwright Page.screenshot 写入 screenshot.png（Marvis 日更）。\n",
            encoding="utf-8",
        )

    fields, headers, buttons = ecp.extract_from_html(html)
    if cat_page.get("table_headers"):
        headers = list(dict.fromkeys(list(headers) + list(cat_page["table_headers"])))
    if cat_page.get("buttons_seen"):
        buttons = list(dict.fromkeys(list(buttons) + list(cat_page["buttons_seen"])))

    if not fields or "table" not in fields:
        fields = {
            "filters": {"type": "group", "required": False},
            "table": {"type": "table", "columns": headers},
        }

    ecp._write_json(dest / "fields.json", fields)
    ecp._write_json(
        dest / "components.json",
        {
            "layout": ["search_bar", "toolbar", "main_table", "pagination"],
            "table_headers": headers,
            "buttons": buttons,
            "inferred_from": src_label,
        },
    )
    ecp._write_json(
        dest / "routes.json",
        {
            "route": route or cat_page.get("route") or "",
            "full_url": cat_page.get("full_url") or "",
        },
    )
    packaged_kind = "skeleton" if is_real_skeleton_asset(dest) else "catalog-minimal"
    ecp._write_json(
        dest / "metadata.json",
        {
            "page_id": page_id,
            "title": title or cat_page.get("title") or page_id,
            "menu": menu or cat_page.get("module") or "",
            "packed_at": ecp._now(),
            "source_html": src_label,
            "packaged_kind": packaged_kind,
            "pipeline": "erp-clone-v1",
        },
    )

    tpl = ecp.PROMPT_TPL.read_text(encoding="utf-8") if ecp.PROMPT_TPL.is_file() else ""
    meta_j = ecp._read_json(dest / "metadata.json", {})
    routes_j = ecp._read_json(dest / "routes.json", {})
    btn_lines = "\n".join(f"- {b}" for b in buttons) or "- （待补）"
    prompt = (
        tpl.replace("{{page_id}}", page_id)
        .replace("{{title}}", str(meta_j.get("title") or page_id))
        .replace("{{menu}}", str(meta_j.get("menu") or ""))
        .replace("{{route}}", str(routes_j.get("route") or ""))
        .replace("{{buttons}}", btn_lines)
    )
    (dest / "prompt.md").write_text(prompt, encoding="utf-8")


def process_page(cat_page: dict) -> str:
    page_id = str(cat_page.get("id") or "").strip()
    if not page_id:
        return "skip"
    dest = ecp.ASSETS / page_id
    title = str(cat_page.get("title") or page_id)
    menu = str(cat_page.get("module") or "")
    route = str(cat_page.get("route") or "")

    if is_real_skeleton_asset(dest):
        html = (dest / "page.html").read_text(encoding="utf-8", errors="replace")
        meta = ecp._read_json(dest / "metadata.json", {})
        src = str(meta.get("source_html") or str(dest / "page.html"))
        write_pack_artifacts(
            page_id,
            html,
            src_label=src,
            cat_page=cat_page,
            route=route,
            title=title,
            menu=menu,
            write_html=False,
            write_css=False,
        )
        return "refreshed_skeleton"

    headers = list(cat_page.get("table_headers") or [])
    buttons = list(cat_page.get("buttons_seen") or [])
    html = build_minimal_html(title, headers, buttons)
    write_pack_artifacts(
        page_id,
        html,
        src_label="catalog-minimal-stub",
        cat_page=cat_page,
        route=route,
        title=title,
        menu=menu,
        write_html=True,
        write_css=True,
    )
    return "minimal_new"


def main() -> int:
    cat = ecp._read_json(ecp.CATALOG, {})
    pages = list(cat.get("pages") or [])
    pages.sort(key=lambda p: (module_rank(str(p.get("module") or "")), str(p.get("id") or "")))

    stats = {"refreshed_skeleton": 0, "minimal_new": 0, "skip": 0}
    packaged_ids: list[str] = []

    for p in pages:
        pid = str(p.get("id") or "").strip()
        if not pid:
            stats["skip"] += 1
            continue
        kind = process_page(p)
        stats[kind] = stats.get(kind, 0) + 1
        packaged_ids.append(pid)

    idx = ecp.build_index_from_catalog()
    print(
        json.dumps(
            {
                "ok": True,
                "processed": len(packaged_ids),
                "stats": stats,
                "index_stats": idx.get("stats"),
                "first_10_ids": packaged_ids[:10],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
