#!/usr/bin/env python3
"""ERP Clone Pipeline — HTML 源码 → page_assets → prompt（DEC-0011）

放弃：截图猜布局。
统一：Render HTML → fields/components/prompt → Vue。

用法见 erp-clone/README.md
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLONE = ROOT / "erp-clone"
ASSETS = CLONE / "page_assets"
INDEX_PATH = CLONE / "PAGE_INDEX.json"
ACCURACY_PATH = CLONE / "CLONE_ACCURACY.json"
PROMPT_TPL = CLONE / "prompts" / "_PAGE_PROMPT_TEMPLATE.md"
SKELETONS = Path(
    "/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai/html-skeletons"
)
CATALOG = Path(
    "/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai/MENU_CATALOG.json"
)
CAPTURE_SCRIPT = ROOT / "scripts" / "gjp_capture_page_html.py"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


class _FormFieldParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.fields: dict[str, dict[str, Any]] = {}
        self.buttons: list[str] = []
        self.headers: list[str] = []
        self._in_th = False
        self._th_buf = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k: (v or "") for k, v in attrs}
        if tag in {"input", "select", "textarea"}:
            name = ad.get("name") or ad.get("id") or ad.get("placeholder") or f"field_{len(self.fields)}"
            name = re.sub(r"\s+", "_", name.strip())[:64] or f"field_{len(self.fields)}"
            typ = ad.get("type") or tag
            if tag == "select":
                typ = "select"
            if tag == "textarea":
                typ = "textarea"
            self.fields[name] = {
                "type": typ,
                "required": "required" in ad,
                "placeholder": ad.get("placeholder") or "",
            }
        if tag == "button" or (tag == "a" and "btn" in (ad.get("class") or "")):
            pass
        if tag == "th":
            self._in_th = True
            self._th_buf = ""

    def handle_data(self, data: str) -> None:
        if self._in_th:
            self._th_buf += data.strip()

    def handle_endtag(self, tag: str) -> None:
        if tag == "th" and self._in_th:
            self._in_th = False
            t = self._th_buf.strip()
            if t and t not in self.headers:
                self.headers.append(t)


def extract_from_html(html: str) -> tuple[dict[str, Any], list[str], list[str]]:
    p = _FormFieldParser()
    try:
        p.feed(html[:800_000])
    except Exception:  # noqa: BLE001
        pass
    # buttons from text heuristics
    buttons = []
    for m in re.finditer(r">\s*(新增|审核|打印|导出|保存|删除|查询|重置|作废|过账|反过账)\s*<", html):
        b = m.group(1)
        if b not in buttons:
            buttons.append(b)
    return p.fields, p.headers, buttons or ["查询", "新增", "导出"]


def build_index_from_catalog() -> dict[str, Any]:
    cat = _read_json(CATALOG, {})
    pages_out: dict[str, Any] = {}
    for p in cat.get("pages") or []:
        pid = str(p.get("id") or "").strip()
        if not pid:
            continue
        asset_dir = ASSETS / pid
        status = "pending"
        if (asset_dir / "metadata.json").is_file():
            status = "packaged"
        elif p.get("has_html_skeleton") or (SKELETONS / f"{pid}.html").is_file():
            status = "captured"
        pages_out[pid] = {
            "menu": p.get("module") or "",
            "title": p.get("title") or pid,
            "url": p.get("route") or "",
            "full_url": p.get("full_url") or "",
            "md_file": p.get("md_file") or "",
            "html": f"page_assets/{pid}/page.html" if status == "packaged" else "",
            "css": f"page_assets/{pid}/styles.css" if status == "packaged" else "",
            "prompt": f"page_assets/{pid}/prompt.md" if status == "packaged" else "",
            "status": status,
            "table_headers": p.get("table_headers") or [],
            "buttons_seen": p.get("buttons_seen") or [],
            "quality": p.get("quality"),
        }
    idx = {
        "schema": "zzerp-erp-clone-page-index-v1",
        "updated_at": _now(),
        "source_catalog": str(CATALOG),
        "stats": {
            "total": len(pages_out),
            "pending": sum(1 for v in pages_out.values() if v["status"] == "pending"),
            "captured": sum(1 for v in pages_out.values() if v["status"] == "captured"),
            "packaged": sum(1 for v in pages_out.values() if v["status"] == "packaged"),
            "generated": sum(1 for v in pages_out.values() if v["status"] == "generated"),
            "merged": sum(1 for v in pages_out.values() if v["status"] == "merged"),
        },
        "pages": pages_out,
    }
    _write_json(INDEX_PATH, idx)
    return idx


def pack_page(
    page_id: str,
    *,
    html_path: Path | None = None,
    route: str = "",
    title: str = "",
    menu: str = "",
) -> dict[str, Any]:
    page_id = page_id.strip()
    dest = ASSETS / page_id
    dest.mkdir(parents=True, exist_ok=True)

    src_html = html_path
    if src_html is None:
        for cand in (
            SKELETONS / f"{page_id}.full.html",
            SKELETONS / f"{page_id}.html",
            dest / "page.html",
        ):
            if cand.is_file():
                src_html = cand
                break
    if src_html is None or not src_html.is_file():
        return {"ok": False, "error": f"找不到 HTML：先 capture 或指定 --html（id={page_id}）"}

    html = src_html.read_text(encoding="utf-8", errors="replace")
    (dest / "page.html").write_text(html, encoding="utf-8")

    # CSS: pull <style> blocks
    styles = "\n\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.I | re.S))
    meta_css_hints = ""
    meta_p = SKELETONS / f"{page_id}.meta.json"
    meta = _read_json(meta_p, {})
    if meta.get("style_hints"):
        meta_css_hints = "/* style_hints from capture */\n" + json.dumps(
            meta.get("style_hints"), ensure_ascii=False, indent=2
        )
    (dest / "styles.css").write_text((styles or "/* no inline style blocks */\n") + "\n" + meta_css_hints, encoding="utf-8")

    # screenshot placeholder note
    shot = dest / "screenshot.png"
    if not shot.is_file():
        (dest / "screenshot.TODO.md").write_text(
            "用 CDP/Playwright Page.screenshot 写入 screenshot.png（Marvis 日更）。\n",
            encoding="utf-8",
        )

    fields, headers, buttons = extract_from_html(html)
    # enrich from catalog
    cat = _read_json(CATALOG, {})
    cat_page = next((p for p in (cat.get("pages") or []) if p.get("id") == page_id), {}) or {}
    if cat_page.get("table_headers"):
        headers = list(dict.fromkeys(list(headers) + list(cat_page["table_headers"])))
    if cat_page.get("buttons_seen"):
        buttons = list(dict.fromkeys(list(buttons) + list(cat_page["buttons_seen"])))

    if not fields:
        # schema stub from headers as display columns
        fields = {
            "filters": {"type": "group", "required": False},
            "table": {"type": "table", "columns": headers},
        }

    _write_json(dest / "fields.json", fields)
    _write_json(
        dest / "components.json",
        {
            "layout": ["search_bar", "toolbar", "main_table", "pagination"],
            "table_headers": headers,
            "buttons": buttons,
            "inferred_from": src_html.name,
        },
    )
    _write_json(
        dest / "routes.json",
        {
            "route": route or cat_page.get("route") or meta.get("route") or "",
            "full_url": cat_page.get("full_url") or meta.get("url") or "",
        },
    )
    _write_json(
        dest / "metadata.json",
        {
            "page_id": page_id,
            "title": title or cat_page.get("title") or page_id,
            "menu": menu or cat_page.get("module") or "",
            "packed_at": _now(),
            "source_html": str(src_html),
            "pipeline": "erp-clone-v1",
        },
    )

    tpl = PROMPT_TPL.read_text(encoding="utf-8") if PROMPT_TPL.is_file() else ""
    meta_j = _read_json(dest / "metadata.json", {})
    routes_j = _read_json(dest / "routes.json", {})
    btn_lines = "\n".join(f"- {b}" for b in buttons) or "- （待补）"
    prompt = (
        tpl.replace("{{page_id}}", page_id)
        .replace("{{title}}", str(meta_j.get("title") or page_id))
        .replace("{{menu}}", str(meta_j.get("menu") or ""))
        .replace("{{route}}", str(routes_j.get("route") or ""))
        .replace("{{buttons}}", btn_lines)
    )
    (dest / "prompt.md").write_text(prompt, encoding="utf-8")

    # update index entry
    idx = _read_json(INDEX_PATH, {"pages": {}})
    pages = idx.setdefault("pages", {})
    pages[page_id] = {
        **(pages.get(page_id) or {}),
        "menu": meta_j.get("menu"),
        "title": meta_j.get("title"),
        "url": routes_j.get("route"),
        "html": f"page_assets/{page_id}/page.html",
        "css": f"page_assets/{page_id}/styles.css",
        "prompt": f"page_assets/{page_id}/prompt.md",
        "status": "packaged",
        "packed_at": _now(),
    }
    idx["updated_at"] = _now()
    _write_json(INDEX_PATH, idx)

    return {"ok": True, "page_id": page_id, "dir": str(dest), "fields": len(fields), "headers": headers, "buttons": buttons}


def cmd_capture(args: argparse.Namespace) -> int:
    if not CAPTURE_SCRIPT.is_file():
        print(json.dumps({"ok": False, "error": "missing gjp_capture_page_html.py"}, ensure_ascii=False))
        return 1
    name = args.id
    cmd = [
        sys.executable,
        str(CAPTURE_SCRIPT),
        "--cdp",
        args.cdp,
        "--mode",
        "singlefile",
        "--name",
        name,
    ]
    if args.route:
        cmd += ["--route", args.route]
    print("+", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        return r.returncode
    out = pack_page(name, route=args.route or "")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


def cmd_pack(args: argparse.Namespace) -> int:
    html = Path(args.html) if args.html else None
    out = pack_page(args.id, html_path=html, route=args.route or "", title=args.title or "", menu=args.menu or "")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


def cmd_index(_: argparse.Namespace) -> int:
    idx = build_index_from_catalog()
    # merge existing packaged statuses
    print(json.dumps({"ok": True, "stats": idx.get("stats"), "path": str(INDEX_PATH)}, ensure_ascii=False, indent=2))
    return 0


def cmd_accuracy(_: argparse.Namespace) -> int:
    idx = _read_json(INDEX_PATH, {})
    pages = idx.get("pages") or {}
    rows = []
    for pid, p in pages.items():
        st = p.get("status") or "pending"
        completion = {"pending": 0, "captured": 20, "packaged": 40, "prompted": 50, "generated": 80, "verified": 90, "merged": 100}.get(
            st, 0
        )
        consistency = 0
        verify = CLONE / "verify" / f"{pid}.json"
        if verify.is_file():
            consistency = float((_read_json(verify, {}) or {}).get("consistency_pct") or 0)
        elif st in {"packaged", "generated", "verified", "merged"}:
            consistency = None  # 待 Codex
        rows.append(
            {
                "page_id": pid,
                "title": p.get("title") or pid,
                "status": st,
                "completion_pct": completion,
                "consistency_pct": consistency,
            }
        )
    merged = sum(1 for r in rows if r["status"] == "merged")
    avg_c = round(sum(r["completion_pct"] for r in rows) / max(len(rows), 1), 1)
    cons_vals = [r["consistency_pct"] for r in rows if isinstance(r["consistency_pct"], (int, float))]
    avg_k = round(sum(cons_vals) / len(cons_vals), 1) if cons_vals else 0
    data = {
        "schema": "zzerp-clone-accuracy-v1",
        "updated_at": _now(),
        "kpi_name": "Clone Accuracy",
        "pages": sorted(rows, key=lambda x: -x["completion_pct"])[:50],  # top board; full in index
        "pages_full_count": len(rows),
        "summary": {
            "total_indexed": len(rows),
            "merged": merged,
            "packaged": sum(1 for r in rows if r["status"] == "packaged"),
            "avg_completion_pct": avg_c,
            "avg_consistency_pct": avg_k,
            "boss_one_liner": (
                f"Clone：已索引 {len(rows)} 页 · 已打包 "
                f"{sum(1 for r in rows if r['status']=='packaged')} · "
                f"已合入 {merged} · 平均完成度 {avg_c}%"
            ),
        },
    }
    _write_json(ACCURACY_PATH, data)
    # boss markdown
    md = [
        f"# Clone Accuracy · {_now()}",
        "",
        f"> {data['summary']['boss_one_liner']}",
        "",
        "| 页面 | 状态 | 完成度 | 一致性 |",
        "|------|------|--------|--------|",
    ]
    for r in data["pages"][:30]:
        cons = r["consistency_pct"] if r["consistency_pct"] is not None else "—"
        md.append(f"| {r['title']} | {r['status']} | {r['completion_pct']}% | {cons} |")
    (CLONE / "CLONE_ACCURACY.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(data["summary"], ensure_ascii=False, indent=2))
    return 0


def cmd_pack_priority(_: argparse.Namespace) -> int:
    """打包已有 skeleton 的优先页。"""
    priority = [
        "sell_order_list",
        "sell_bill_list",
        "purchase_order_list",
        "purchase_bill_list",
        "goods_list",
        "inventory_search",
        "received_list",
        "payment_list",
        "businessOverview",
    ]
    results = []
    for pid in priority:
        if (SKELETONS / f"{pid}.html").is_file() or (SKELETONS / f"{pid}.full.html").is_file():
            results.append(pack_page(pid))
        else:
            results.append({"ok": False, "page_id": pid, "error": "no skeleton yet"})
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="ERP Clone Pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_cap = sub.add_parser("capture", help="CDP 抓页并打包 page_assets")
    p_cap.add_argument("--cdp", default="http://127.0.0.1:9226")
    p_cap.add_argument("--route", default="")
    p_cap.add_argument("--id", required=True)

    p_pack = sub.add_parser("pack", help="从已有 HTML/skeleton 打包资产")
    p_pack.add_argument("--id", required=True)
    p_pack.add_argument("--html", default="")
    p_pack.add_argument("--route", default="")
    p_pack.add_argument("--title", default="")
    p_pack.add_argument("--menu", default="")

    sub.add_parser("index", help="从 MENU_CATALOG 刷新 PAGE_INDEX")
    sub.add_parser("accuracy", help="刷新 Clone Accuracy KPI")
    sub.add_parser("pack-priority", help="打包已有 skeleton 的优先页")

    args = ap.parse_args()
    for d in (CLONE / "capture", CLONE / "transform", CLONE / "generated", CLONE / "verify", ASSETS):
        d.mkdir(parents=True, exist_ok=True)

    if args.cmd == "capture":
        return cmd_capture(args)
    if args.cmd == "pack":
        return cmd_pack(args)
    if args.cmd == "index":
        return cmd_index(args)
    if args.cmd == "accuracy":
        return cmd_accuracy(args)
    if args.cmd == "pack-priority":
        return cmd_pack_priority(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
