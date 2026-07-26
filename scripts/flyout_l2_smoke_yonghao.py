#!/usr/bin/env python3
"""张永昊账号：悬浮二级菜单全量点开冒烟。

判定失败：页面仍「加载中」、含「骨架已挂 / 已挂菜单 / 即将接通 / 未指定入口」、
或打开后空白壳超过阈值。
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from zezong.erp_menu import menu_for_api

BASE = "http://127.0.0.1:8765/"
USER = "zzgfdsa"
PASSWORD = "zzgfdsa2026"
OUT = Path(__file__).resolve().parents[1] / "docs" / "FLYOUT_L2_SMOKE_张永昊.md"

FAIL_MARKERS = (
    "骨架已挂",
    "已挂菜单",
    "即将接通",
    "未指定入口",
    "功能未接通",
    "暂未接通",
)


def collect_items() -> list[dict]:
    api = menu_for_api(user="张永昊")
    items: list[dict] = []
    seen: set[str] = set()
    # 常用飞出（前端写死，与管家婆 11 项对齐）
    fav = [
        ("常用", "常用功能", "history", "经营历程"),
        ("常用", "常用功能", "r_price_track", "价格跟踪报表"),
        ("常用", "常用功能", "stock_query", "库存查询"),
        ("常用", "常用功能", "overdue_arap", "超期应收应付查询"),
        ("常用", "常用功能", "r_op_daily", "操作员日报"),
        ("常用", "常用功能", "goods_list", "商品信息"),
        ("常用", "常用功能", "r_psi", "进销存综合分析"),
        ("常用", "常用功能", "r_profit_analysis", "利润分析"),
        ("常用", "常用功能", "stock_history", "历史库存查询"),
        ("常用", "常用功能", "r_po_exec", "进货订单执行表"),
        ("常用", "常用功能", "r_tier", "客户分层管理"),
    ]
    for nav, col, iid, title in fav:
        items.append({"nav": nav, "col": col, "id": iid, "title": title, "status": "live"})
        seen.add(f"fav:{iid}")
    for nav in api.get("menu") or []:
        ntitle = nav.get("title") or nav.get("id")
        for col in nav.get("columns") or []:
            ctitle = col.get("title") or ""
            for it in col.get("items") or []:
                if it.get("hidden"):
                    continue
                key = it["id"]
                # 跨导航重复 id（收款单等）仍测一次足够；报表别名再测
                dedupe = f"{nav.get('id')}:{key}"
                if dedupe in seen:
                    continue
                seen.add(dedupe)
                items.append(
                    {
                        "nav": ntitle,
                        "col": ctitle,
                        "id": key,
                        "title": it.get("title") or key,
                        "status": it.get("status") or "soon",
                        "module": it.get("module"),
                        "doc_type": it.get("doc_type"),
                    }
                )
    return items


def judge(page) -> tuple[str, str]:
    """return (ok|fail|warn, detail)"""
    try:
        text = page.evaluate(
            """() => {
              const on = document.querySelector('#content .panel.on')
                || document.querySelector('.panel.on')
                || document.querySelector('#content');
              return (on && on.innerText) ? on.innerText : '';
            }"""
        )
    except Exception as e:  # noqa: BLE001
        return "fail", f"读页面失败: {e}"
    text = (text or "").strip()
    low = text.replace("\n", " ")
    for m in FAIL_MARKERS:
        if m in low:
            return "fail", m
    if "加载中" in low:
        return "fail", "卡住加载中"
    if "档案加载中" in low:
        return "fail", "档案未完成"
    if len(text) < 12:
        return "fail", "空白页"
    if "司令台" in low and ("今日必决" in low or "待我审批" in low):
        return "ok", "司令台壳"
    return "ok", low[:60].replace("\n", " ")


def main() -> None:
    items = collect_items()
    results: list[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(BASE + "?smoke=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#user", timeout=15000)
        page.wait_for_function(
            "() => document.querySelectorAll('#user option').length > 1",
            timeout=20000,
        )
        page.select_option("#user", label="张永昊（zzgfdsa）")
        page.evaluate(
            """() => {
              const box = document.getElementById('pwdBox');
              if (box) box.style.display = '';
              const i = document.getElementById('password');
              if (i) i.value = 'zzgfdsa2026';
            }"""
        )
        page.locator("#btnLogin").click()
        page.wait_for_function(
            "() => getComputedStyle(document.getElementById('loginPage')).display === 'none'",
            timeout=20000,
        )
        page.wait_for_function("() => typeof window.openItem === 'function'", timeout=15000)
        # 等登录 enterApp（菜单+首页）收尾，避免冲掉首个打开的菜单
        page.wait_for_function(
            """() => {
              const side = document.getElementById('sideNav');
              return !!(side && side.querySelectorAll('.nav-item').length > 3);
            }""",
            timeout=20000,
        )
        page.wait_for_timeout(400)

        for i, it in enumerate(items, 1):
            payload = {
                "id": it["id"],
                "title": it["title"],
                "status": it.get("status") or "live",
                "module": it.get("module"),
                "doc_type": it.get("doc_type"),
            }
            # smart_* 无 module 时按 id 推断
            if not payload["module"] and str(payload["id"]).startswith("smart_"):
                payload["module"] = str(payload["id"]).replace("smart_", "", 1)
            t0 = time.time()
            expect = (it.get("title") or it["id"] or "")[:6]
            try:
                page.evaluate(
                    """async (it) => {
                      if (typeof openItem !== 'function') throw new Error('no openItem');
                      const r = openItem(it);
                      if (r && typeof r.then === 'function') await r;
                    }""",
                    payload,
                )
                # 等异步报表/智管/addon 把内容画完（含「加载中」字样不算完成）
                # 且当前面板不能仍是「我的工作台」（登录冲页）
                page.wait_for_function(
                    """(expectTitle) => {
                      const on = document.querySelector('#content .panel.on');
                      if (!on) return false;
                      if (on.dataset.key === 'home' && expectTitle && expectTitle !== '常用') return false;
                      const t = (on.innerText || '').trim().replace(/\\s+/g, ' ');
                      if (!t || t.length < 8) return false;
                      if (t.includes('加载中')) return false;
                      if (/^加载\\s/.test(t) && t.length < 40) return false;
                      if (/刷新\\s*$/.test(t) && t.length < 40) return false;
                      if (t.includes('档案加载中')) return false;
                      return true;
                    }""",
                    arg=expect,
                    timeout=15000,
                )
                grade, detail = judge(page)
                # 严格：工作台顶替其它菜单算失败
                if grade == "ok":
                    panel = page.evaluate(
                        "() => (document.querySelector('#content .panel.on')||{}).dataset.key || ''"
                    )
                    if panel == "home" and it["id"] not in (
                        "quick_sale",
                        "favorites",
                    ) and not str(it["title"]).startswith("常用"):
                        grade, detail = "fail", "打开后仍停在工作台（登录/页签冲页）"
            except Exception as e:  # noqa: BLE001
                # 超时后再读一次，避免误杀慢报表
                try:
                    page.wait_for_timeout(800)
                    grade, detail = judge(page)
                    if grade == "ok":
                        detail = detail + " · waited"
                    else:
                        grade, detail = "fail", str(e)[:100]
                except Exception as e2:  # noqa: BLE001
                    grade, detail = "fail", str(e2)[:100]
            ms = int((time.time() - t0) * 1000)
            results.append({**it, "grade": grade, "detail": detail, "ms": ms})
            print(f"[{i}/{len(items)}] {grade} {it['nav']}/{it['title']} ({it['id']}) {ms}ms {detail[:40]}")

        browser.close()

    ok = sum(1 for r in results if r["grade"] == "ok")
    fail = [r for r in results if r["grade"] == "fail"]
    warn = [r for r in results if r["grade"] == "warn"]
    lines = [
        "# 二级飞出功能冒烟 · 张永昊",
        "",
        f"> 生成：{time.strftime('%Y-%m-%d %H:%M')} · `scripts/flyout_l2_smoke_yonghao.py`",
        "",
        f"- 测试入口数：**{len(results)}**（含常用 11 + 各导航飞出；跨导航同 id 按导航分别点）",
        f"- 通过：**{ok}**",
        f"- 失败：**{len(fail)}**",
        f"- 警告：**{len(warn)}**",
        "",
        "## 失败清单",
        "",
    ]
    if not fail:
        lines.append("（无）")
    else:
        lines.append("| 导航 | 分组 | id | 标题 | 原因 |")
        lines.append("|------|------|-----|------|------|")
        for r in fail:
            lines.append(
                f"| {r['nav']} | {r['col']} | `{r['id']}` | {r['title']} | {r['detail'][:80]} |"
            )
    lines += ["", "## 明细", "", "| 导航 | id | 标题 | 结果 | ms | 摘录 |", "|------|-----|------|------|----|------|"]
    for r in results:
        lines.append(
            f"| {r['nav']} | `{r['id']}` | {r['title']} | **{r['grade']}** | {r['ms']} | {r['detail'][:50].replace('|','/')} |"
        )
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT)
    print(json.dumps({"total": len(results), "ok": ok, "fail": len(fail)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
