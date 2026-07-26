#!/usr/bin/env python3
"""张永昊：二级入口里带「新增」的单据 → 点开列表再开新增表单（三级）。"""
from __future__ import annotations

import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from zezong.erp_menu import menu_for_api

BASE = "http://127.0.0.1:8765/"
OUT = Path(__file__).resolve().parents[1] / "docs" / "FLYOUT_L3_FORM_SMOKE_张永昊.md"


def collect_can_new() -> list[dict]:
    api = menu_for_api(user="张永昊")
    items: list[dict] = []
    seen: set[str] = set()
    for nav in api.get("menu") or []:
        ntitle = nav.get("title") or nav.get("id")
        for col in nav.get("columns") or []:
            for it in col.get("items") or []:
                if not it.get("can_new"):
                    continue
                iid = it["id"]
                if iid in seen:
                    continue
                seen.add(iid)
                items.append(
                    {
                        "nav": ntitle,
                        "id": iid,
                        "title": it.get("title") or iid,
                        "doc_type": it.get("doc_type"),
                    }
                )
    return items


def main() -> None:
    items = collect_can_new()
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
        page.wait_for_timeout(500)

        for i, it in enumerate(items, 1):
            t0 = time.time()
            grade, detail = "fail", ""
            try:
                page.evaluate(
                    """async (it) => {
                      const r = openItem(it);
                      if (r && typeof r.then === 'function') await r;
                    }""",
                    {
                        "id": it["id"],
                        "title": it["title"],
                        "status": "live",
                        "doc_type": it.get("doc_type"),
                    },
                )
                page.wait_for_timeout(400)
                # 点「新增」类按钮
                clicked = page.evaluate(
                    """() => {
                      const on = document.querySelector('#content .panel.on') || document.body;
                      const btns = [...on.querySelectorAll('button, a, .btn, [role=button]')];
                      const hit = btns.find((b) => {
                        const t = (b.innerText || b.textContent || '').replace(/\\s+/g, '');
                        return t.includes('新增') || t.includes('+新增') || t === '+' || t.startsWith('＋');
                      });
                      if (!hit) return {ok:false, reason:'无新增按钮', sample: btns.slice(0,8).map(b=>(b.innerText||'').trim()).filter(Boolean)};
                      hit.click();
                      return {ok:true, text:(hit.innerText||'').trim().slice(0,20)};
                    }"""
                )
                page.wait_for_timeout(600)
                form_ok = page.evaluate(
                    """() => {
                      const on = document.querySelector('#content .panel.on') || document.body;
                      const t = (on.innerText || '');
                      const hasForm = !!(on.querySelector('form, .doc-form, .editor, .modal.on, .drawer.on, input, textarea, select'));
                      const markers = ['保存', '过账', '存草稿', '取消', '明细', '货号', '往来', '客户', '供应商'];
                      const hit = markers.filter((m) => t.includes(m));
                      if (t.includes('骨架已挂') || t.includes('即将接通') || t.includes('功能未接通')) {
                        return {ok:false, reason:'未接通占位'};
                      }
                      if (hasForm && hit.length >= 1) return {ok:true, hit};
                      if (hit.length >= 2) return {ok:true, hit};
                      return {ok:false, reason:'表单特征不足', hit, head:t.replace(/\\s+/g,' ').slice(0,80)};
                    }"""
                )
                if not clicked.get("ok"):
                    # addon 空表也可能没有新增——标 warn
                    grade, detail = "warn", f"无新增按钮: {clicked}"
                elif form_ok.get("ok"):
                    grade, detail = "ok", f"新增→表单 {form_ok.get('hit')}"
                else:
                    grade, detail = "fail", str(form_ok)[:120]
            except Exception as e:  # noqa: BLE001
                grade, detail = "fail", str(e)[:120]
            ms = int((time.time() - t0) * 1000)
            results.append({**it, "grade": grade, "detail": detail, "ms": ms})
            print(f"[{i}/{len(items)}] {grade} {it['nav']}/{it['title']} {ms}ms {detail[:60]}")

        browser.close()

    ok = sum(1 for r in results if r["grade"] == "ok")
    fail = [r for r in results if r["grade"] == "fail"]
    warn = [r for r in results if r["grade"] == "warn"]
    lines = [
        "# 三级开单表单冒烟 · 张永昊",
        "",
        f"> 生成：{time.strftime('%Y-%m-%d %H:%M')} · `scripts/flyout_l3_form_smoke_yonghao.py`",
        "",
        f"- 可新增入口：**{len(results)}**",
        f"- 通过：**{ok}** · 失败：**{len(fail)}** · 警告：**{len(warn)}**",
        "",
        "## 失败",
        "",
    ]
    if not fail:
        lines.append("（无）")
    else:
        for r in fail:
            lines.append(f"- {r['nav']}/{r['title']} (`{r['id']}`): {r['detail']}")
    lines += ["", "## 明细", "", "| 导航 | 标题 | 结果 | ms | 摘录 |", "|------|------|------|----|------|"]
    for r in results:
        lines.append(
            f"| {r['nav']} | {r['title']} | **{r['grade']}** | {r['ms']} | {str(r['detail'])[:70].replace('|','/')} |"
        )
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT)
    print(json.dumps({"total": len(results), "ok": ok, "fail": len(fail), "warn": len(warn)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
