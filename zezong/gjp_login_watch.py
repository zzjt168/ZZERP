#!/usr/bin/env python3
"""看守：检测到管家婆网页登录后，自动灌空明细 + 探针退货。

⚠️ 登录唯一入口：Cursor 右侧浏览器（防互挤下线）。
不要再跑 gjp_chrome_cdp.sh 去扫码。本模块只从已有会话/CDP 读 token。

用法：
  # 先在 Cursor 右侧登录管家婆
  PYTHONPATH=. python -m zezong.gjp_login_watch --once   # 试一次
  PYTHONPATH=. python -m zezong.gjp_login_watch --loop   # 后台轮询
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from .config import load_config
from .gjp_live_pull import auth_from_cdp
from .gjp_web_client import (
    discover_return_apis,
    save_session,
    sync_pending_details,
)

LOG = Path("/tmp/gjp_login_watch.log")


def _log(msg: str) -> None:
    line = f"{datetime.now().isoformat(timespec='seconds')} {msg}"
    print(line, flush=True)
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def try_capture_and_sync(*, outbound_limit: int = 400) -> dict:
    auth = auth_from_cdp()
    if not auth.get("token") or not auth.get("esn"):
        return {"ok": False, "error": "no_auth"}
    cfg = load_config()
    save_session(auth["token"], auth["esn"], cfg, source="cdp_watch")
    _log(f"session saved token_len={len(auth['token'])}")

    out: dict = {"ok": True, "session": True}
    # 1) 库存其它单空明细（当前主缺口）
    out["stock_io"] = sync_pending_details(
        cfg,
        kinds=["other_in", "other_out"],
        limit_per_kind=300,
        workers=8,
    )
    _log(f"stock_io sync: {json.dumps(out['stock_io'], ensure_ascii=False)[:300]}")

    # 2) 销售单空明细
    out["outbound"] = sync_pending_details(
        cfg, kinds=["outbound"], limit_per_kind=outbound_limit, workers=8
    )
    _log(f"outbound sync: {json.dumps(out['outbound'], ensure_ascii=False)[:300]}")

    # 3) 探针退货
    disc = discover_return_apis(cfg)
    out["discover_returns"] = {
        "ok": disc.get("ok"),
        "found": disc.get("found"),
        "path": disc.get("path"),
    }
    _log(f"discover_returns: {out['discover_returns']}")

    # 4) 退货 / 收付款 / 费用
    out["rest"] = sync_pending_details(
        cfg,
        kinds=["sales_return", "purchase_return", "receipt", "payment", "other_expense"],
        limit_per_kind=200,
        workers=6,
    )
    _log(f"rest sync: {json.dumps(out['rest'], ensure_ascii=False)[:300]}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=int, default=20)
    ap.add_argument("--outbound-limit", type=int, default=400)
    args = ap.parse_args()
    if args.once or not args.loop:
        r = try_capture_and_sync(outbound_limit=args.outbound_limit)
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return
    _log("watch loop start")
    while True:
        r = try_capture_and_sync(outbound_limit=args.outbound_limit)
        if r.get("ok"):
            _log("sync wave done — sleeping 10min before next")
            time.sleep(600)
        else:
            time.sleep(max(5, args.interval))


if __name__ == "__main__":
    main()
