#!/usr/bin/env python3
"""Watch CDP Chrome for Guanjiapo login → save session → fill pending details.

Run after: bash scripts/gjp_chrome_cdp.sh
Boss scans WeChat QR once; this script does the rest.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

LOG = Path("/tmp/gjp_login_watch.log")


def log(msg: str) -> None:
    line = f"{datetime.now().isoformat(timespec='seconds')} {msg}"
    print(line, flush=True)
    LOG.write_text(
        (LOG.read_text(encoding="utf-8") if LOG.exists() else "") + line + "\n",
        encoding="utf-8",
    )


def try_auth() -> dict:
    from zezong.gjp_live_pull import auth_from_cdp

    return auth_from_cdp() or {}


def ensure_on_login_or_app() -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return
    try:
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            if not b.contexts:
                return
            ctx = b.contexts[0]
            pages = list(ctx.pages)
            # 已在微信二维码页：别跳走，等老板扫
            for pg in pages:
                if "open.weixin.qq.com" in pg.url or "qrconnect" in pg.url:
                    log(f"browser url={pg.url[:120]} (waiting scan)")
                    return
            page = pages[0] if pages else ctx.new_page()
            if "graspishop" not in page.url and "weixin" not in page.url:
                page.goto(
                    "https://web.graspishop.com/login/index.html#/accountLogin",
                    wait_until="domcontentloaded",
                    timeout=60000,
                )
            if "login" in page.url and "templogin" not in page.url:
                page.evaluate(
                    """() => {
                  const el = [...document.querySelectorAll('*')].find(e => (e.innerText||'').trim()==='微信登录');
                  if (el) el.click();
                }"""
                )
                time.sleep(2)
            urls = [pg.url[:100] for pg in ctx.pages]
            log(f"browser urls={urls}")
    except Exception as e:  # noqa: BLE001
        log(f"ensure page: {e}")


def main() -> int:
    from zezong.config import load_config
    from zezong.gjp_web_client import save_session, sync_pending_details

    cfg = load_config()
    log("watch start — scan WeChat QR on CDP Chrome if needed")
    ensure_on_login_or_app()
    deadline = time.time() + 30 * 60  # 30 min
    auth = {}
    while time.time() < deadline:
        auth = try_auth()
        if auth.get("token") and auth.get("esn"):
            break
        log("waiting login…")
        time.sleep(8)
        ensure_on_login_or_app()
    if not (auth.get("token") and auth.get("esn")):
        log("timeout — no login")
        return 1
    path = save_session(auth["token"], auth["esn"], cfg, source="cdp_watch")
    log(f"session saved {path} token_len={len(auth['token'])} esn_len={len(auth['esn'])}")
    # Big fill: outbound empties + returns + money
    out = sync_pending_details(
        cfg,
        kinds=["outbound", "sales_return", "purchase_return", "receipt", "payment"],
        limit_per_kind=400,
    )
    Path("/tmp/gjp_pending_sync_result.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    log(f"pending sync ok={out.get('ok')} results={json.dumps(out.get('results'), ensure_ascii=False)[:500]}")
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
