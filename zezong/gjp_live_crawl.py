"""管家婆网页版 · 左侧栏顺序巡航学习（CDP 接已开 Chrome）。

用法：
  1) 先起带调试口的 Chrome（独立配置目录，避免抢默认配置）：
     bash scripts/gjp_chrome_cdp.sh
  2) 在该窗口用微信扫码登录一次（只需一次）
  3) PYTHONPATH=. python -m zezong.gjp_live_crawl

产物：docs/graspishop-shots/crawl-YYYYMMDD/ + docs/gjp-learning/nav_crawl.json
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "graspishop-shots"
LEARN = ROOT / "docs" / "gjp-learning"

# 与 FULL_MENU / 管家婆左侧一致
NAV_ORDER = [
    "常用",
    "概况",
    "商品",
    "客户",
    "进货",
    "销售",
    "库存",
    "财务",
    "报表",
    "档案",
    "员工",
    "设置",
    "服务",
    "会员",
    "网店",
    "组装",
    "短信",
]


def _day_dir() -> Path:
    d = SHOTS / f"crawl-{datetime.now().strftime('%Y%m%d')}"
    d.mkdir(parents=True, exist_ok=True)
    LEARN.mkdir(parents=True, exist_ok=True)
    return d


def _safe(name: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff\-]+", "_", name)[:40]


def wait_logged_in(page, timeout_sec: int = 600) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout_sec:
        url = page.url or ""
        title = page.title() or ""
        if "workSpace" in url or "工作台" in title or ("login" not in url and "graspishop.com" in url and "version" in url):
            return True
        page.wait_for_timeout(2000)
        try:
            page.reload(wait_until="domcontentloaded", timeout=15000)
        except Exception:  # noqa: BLE001
            pass
    return False


def click_nav(page, label: str) -> bool:
    """尽量点中左侧栏同名项。"""
    selectors = [
        f"text={label}",
        f"[title='{label}']",
        f"div:text-is('{label}')",
        f"span:text-is('{label}')",
        f"li:has-text('{label}')",
    ]
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.count() == 0:
                continue
            box = loc.bounding_box()
            # 侧栏一般在左侧 200px 内
            if box and box.get("x", 999) > 220:
                continue
            loc.click(timeout=2500)
            page.wait_for_timeout(1200)
            return True
        except Exception:  # noqa: BLE001
            continue
    # 兜底：按可见文本在左半屏点
    try:
        handle = page.evaluate_handle(
            """(label) => {
              const nodes = [...document.querySelectorAll('body *')];
              for (const n of nodes) {
                const t = (n.innerText || n.textContent || '').trim();
                if (t === label) {
                  const r = n.getBoundingClientRect();
                  if (r.width > 0 && r.height > 0 && r.x < 200) return n;
                }
              }
              return null;
            }""",
            label,
        )
        el = handle.as_element()
        if el:
            el.click()
            page.wait_for_timeout(1200)
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def page_digest(page) -> dict[str, Any]:
    try:
        return page.evaluate(
            """() => {
              const texts = [...document.querySelectorAll('h1,h2,h3,button,a,th')]
                .map(e => (e.innerText||'').trim())
                .filter(t => t && t.length < 40)
                .slice(0, 80);
              return {
                title: document.title,
                url: location.href,
                headings: [...new Set(texts)].slice(0, 40),
              };
            }"""
        )
    except Exception as e:  # noqa: BLE001
        return {"title": page.title(), "url": page.url, "error": str(e)}


def run(cdp: str = "http://127.0.0.1:9222", wait_login: int = 600) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    out_dir = _day_dir()
    report: dict[str, Any] = {
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "nav_order": NAV_ORDER,
        "items": [],
        "ok": False,
    }

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(cdp)
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        page = None
        for pg in ctx.pages:
            if "graspishop" in (pg.url or ""):
                page = pg
                break
        if page is None:
            page = ctx.new_page()
            page.goto("https://web.graspishop.com/", wait_until="domcontentloaded")

        page.bring_to_front()
        page.screenshot(path=str(out_dir / "00-start.png"), full_page=False)

        if "login" in (page.url or ""):
            print("等待微信扫码登录管家婆（最多 %s 秒）…" % wait_login)
            page.screenshot(path=str(out_dir / "00-login.png"), full_page=False)
            if not wait_logged_in(page, wait_login):
                report["error"] = "login_timeout"
                (LEARN / "nav_crawl.json").write_text(
                    json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                return report

        # 进工作台
        if "workSpace" not in (page.url or ""):
            try:
                page.goto("https://web.graspishop.com/", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(2000)
            except Exception:  # noqa: BLE001
                pass

        for i, label in enumerate(NAV_ORDER):
            item: dict[str, Any] = {"label": label, "ok": False}
            clicked = click_nav(page, label)
            page.wait_for_timeout(800)
            shot = out_dir / f"{i:02d}-{_safe(label)}.png"
            try:
                page.screenshot(path=str(shot), full_page=False)
                item["shot"] = str(shot.relative_to(ROOT))
            except Exception as e:  # noqa: BLE001
                item["shot_error"] = str(e)
            dig = page_digest(page)
            item.update(dig)
            item["clicked"] = clicked
            item["ok"] = bool(clicked or dig.get("headings"))
            report["items"].append(item)
            print(f"[{i+1}/{len(NAV_ORDER)}] {label} clicked={clicked} url={(dig.get('url') or '')[:60]}")

        report["ok"] = sum(1 for x in report["items"] if x.get("clicked")) >= 8
        report["finished_at"] = datetime.now().isoformat(timespec="seconds")
        (LEARN / "nav_crawl.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (out_dir / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print("报告:", LEARN / "nav_crawl.json")
        return report


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--cdp", default="http://127.0.0.1:9222")
    ap.add_argument("--wait-login", type=int, default=600)
    args = ap.parse_args()
    r = run(cdp=args.cdp, wait_login=args.wait_login)
    return 0 if r.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
