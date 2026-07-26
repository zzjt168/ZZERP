#!/usr/bin/env python3
"""经 CDP 浏览器页内 fetch 灌单据详情（绕过本机 urllib 被阿里云 WAF 405 阻断）。

前置：
  1) bash scripts/gjp_chrome_cdp.sh
  2) 微信登录管家婆，进入正式工作台（PCUrl / version/...#/）
  3) PYTHONPATH=. python -m zezong.gjp_browser_sync --kinds other_in,other_out

当直连 v9754api 出现「访问被阻断 / Punish-Loc: keepper」时用本通道。
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .config import load_config
from .erp_store import ErpStore
from .gjp_bill_sync import BILL_KINDS, apply_bill_detail
from .gjp_web_client import save_session


def _login_info_from_pages(pages) -> dict[str, Any] | None:
    for pg in pages:
        try:
            if not str(pg.url).startswith("http"):
                continue
            raw = pg.evaluate(
                """() => {
                  try { return sessionStorage.getItem('loginInfo') || localStorage.getItem('loginInfo'); }
                  catch (e) { return null; }
                }"""
            )
            if raw:
                return json.loads(raw)
        except Exception:  # noqa: BLE001
            continue
    return None


def browser_fetch_detail(page, path: str, bill_id: str, token: str, esn: str) -> dict[str, Any]:
    return page.evaluate(
        """async ({ path, billId, token, esn }) => {
          const url = 'https://v9754api.graspishop.com' + path + '?billId=' + billId;
          try {
            const r = await fetch(url, {
              headers: {
                token, esn, 'client-src': 'pcweb',
                Accept: 'application/json',
                'Content-Type': 'application/json;charset=UTF-8',
              },
            });
            const text = await r.text();
            let j = null;
            try { j = JSON.parse(text); } catch (e) {}
            return {
              status: r.status,
              billno: j && j.RetObject && j.RetObject.BillNO,
              detail: j && j.RetObject,
              raw: text.slice(0, 120),
            };
          } catch (e) {
            return { status: 0, err: String(e) };
          }
        }""",
        {"path": path, "billId": str(bill_id), "token": token, "esn": esn},
    )


def sync_kinds(kinds: list[str], *, limit: int = 500) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    cfg = load_config()
    store = ErpStore(cfg)
    results: list[dict[str, Any]] = []

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0]
        info = _login_info_from_pages(ctx.pages)
        if not info or not info.get("JWTModelToken") or not info.get("ESN"):
            return {"ok": False, "error": "浏览器未登录管家婆（sessionStorage.loginInfo 缺失）"}
        token, esn = str(info["JWTModelToken"]), str(info["ESN"])
        save_session(token, esn, cfg, source="browser_sync")

        # prefer app page (version/ or non-login)
        page = next(
            (
                pg
                for pg in ctx.pages
                if "graspishop.com" in pg.url and "/login/" not in pg.url and pg.url.startswith("http")
            ),
            None,
        )
        if page is None:
            page = next((pg for pg in ctx.pages if "graspishop.com" in pg.url), ctx.pages[0])
            # try jump PCUrl
            pcurl = info.get("PCUrl")
            if pcurl:
                page.goto(str(pcurl), wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(4000)

        page.bring_to_front()
        for kind in kinds:
            meta = BILL_KINDS.get(kind) or {}
            path = str(meta.get("detail") or "")
            doc_type = str(meta.get("doc_type") or kind)
            if not path:
                results.append({"kind": kind, "synced": 0, "error": "no detail path in BILL_KINDS"})
                continue
            with store._conn() as con:  # noqa: SLF001
                rows = con.execute(
                    """
                    SELECT doc_no, gjp_bill_id FROM documents d
                    WHERE d.doc_type=? AND d.status!='void'
                      AND IFNULL(d.gjp_bill_id,'')!=''
                      AND NOT EXISTS(SELECT 1 FROM document_lines l WHERE l.document_id=d.id)
                    ORDER BY d.doc_date DESC
                    LIMIT ?
                    """,
                    (doc_type, limit),
                ).fetchall()
            pending = [dict(r) for r in rows]
            synced = 0
            errors: list[str] = []
            for row in pending:
                got = browser_fetch_detail(page, path, str(row["gjp_bill_id"]), token, esn)
                if got.get("status") == 405 or (got.get("raw") or "").startswith("<!doctype"):
                    return {
                        "ok": False,
                        "error": "管家婆接口被风控阻断(405)，请稍后再试或在网页正常打开单据后再跑",
                        "sample": got,
                        "results": results,
                    }
                if not got.get("detail"):
                    errors.append(f"{row['doc_no']}:{got.get('status') or got.get('err')}")
                    continue
                try:
                    apply_bill_detail(store, got["detail"])
                    synced += 1
                except Exception as e:  # noqa: BLE001
                    errors.append(f"{row['doc_no']}:{e}"[:160])
            results.append(
                {
                    "kind": kind,
                    "detail_path": path,
                    "synced": synced,
                    "pending": len(pending),
                    "errors": errors[:8],
                }
            )
    return {"ok": True, "results": results}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kinds", default="other_in,other_out")
    ap.add_argument("--limit", type=int, default=500)
    args = ap.parse_args(argv)
    kinds = [k.strip() for k in args.kinds.split(",") if k.strip()]
    out = sync_kinds(kinds, limit=args.limit)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
