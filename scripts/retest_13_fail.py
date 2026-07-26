#!/usr/bin/env python3
"""只复测上次失败的 13 项（张永昊）。"""
from __future__ import annotations

import time
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765/"
ITEMS = [
    {"id": "customer_recon", "title": "客户对账", "status": "live"},
    {"id": "supplier_recon", "title": "供应商对账", "status": "live"},
    {"id": "r_paytong", "title": "支付通对账单", "status": "live"},
    {"id": "r_op_daily", "title": "操作员日报", "status": "live"},
    {"id": "r_tier", "title": "客户分层管理", "status": "live"},
    {"id": "r_gift", "title": "赠品报表", "status": "live"},
    {"id": "a_settle", "title": "结算账户", "status": "live"},
    {"id": "a_expense", "title": "费用科目", "status": "live"},
    {"id": "a_income", "title": "收入科目", "status": "live"},
    {"id": "smart_advisor", "title": "经营参谋", "status": "live", "module": "advisor"},
    {"id": "smart_sales", "title": "销售作战", "status": "live", "module": "sales"},
    {"id": "smart_payroll", "title": "人效薪酬", "status": "live", "module": "payroll"},
    {"id": "smart_cash", "title": "资金风控", "status": "live", "module": "cash"},
]


def judge(page) -> tuple[str, str]:
    text = page.evaluate(
        """() => {
          const on = document.querySelector('#content .panel.on');
          return on ? (on.innerText || '').trim() : '';
        }"""
    )
    low = (text or "").replace("\n", " ")
    if any(x in low for x in ("骨架已挂", "已挂菜单", "未指定入口", "Failed to fetch", "进销存接口异常")):
        for m in ("骨架已挂", "已挂菜单", "未指定入口", "Failed to fetch", "进销存接口异常", "对账加载失败"):
            if m in low:
                return "fail", m
    if "加载中" in low and len(low) < 80:
        return "fail", "卡住加载中"
    if len(low) < 12:
        return "fail", "空白页"
    return "ok", low[:70]


def main() -> None:
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(BASE + "?re13=1", wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#user option').length > 1")
        page.select_option("#user", label="张永昊（zzgfdsa）")
        page.evaluate(
            """() => {
              const b=document.getElementById('pwdBox'); if(b)b.style.display='';
              const i=document.getElementById('password'); if(i)i.value='zzgfdsa2026';
            }"""
        )
        page.click("#btnLogin")
        page.wait_for_function("() => typeof window.openItem === 'function'")
        page.wait_for_timeout(500)

        for it in ITEMS:
            t0 = time.time()
            page.evaluate("(it) => openItem(it)", it)
            try:
                page.wait_for_function(
                    """() => {
                      const on = document.querySelector('#content .panel.on');
                      if (!on) return false;
                      const t = (on.innerText || '').trim();
                      if (!t || t.length < 12) return false;
                      if (/加载中/.test(t) && t.length < 100) return false;
                      if (/Failed to fetch|对账加载失败|进销存接口异常/.test(t) && t.length < 160) return false;
                      return true;
                    }""",
                    timeout=20000,
                )
            except Exception:
                page.wait_for_timeout(1500)
            grade, detail = judge(page)
            ms = int((time.time() - t0) * 1000)
            results.append((grade, it["id"], it["title"], ms, detail))
            print(f"{grade:4} {it['id']:16} {ms:5}ms  {detail[:60]}")
        browser.close()

    ok = sum(1 for r in results if r[0] == "ok")
    fail = [r for r in results if r[0] != "ok"]
    print(f"\nRESULT {ok}/{len(results)} ok, fail={len(fail)}")
    for r in fail:
        print(" FAIL", r)


if __name__ == "__main__":
    main()
