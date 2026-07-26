#!/usr/bin/env python3
"""Fill empty Guanjiapo-mirrored document lines via live session."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from zezong.config import load_config
from zezong.gjp_web_client import apply_return_api_overrides, sync_live, sync_pending_details

LOG = Path("/tmp/gjp_fill_progress.log")


def log(msg: str) -> None:
    print(msg, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(msg + "\n")


def main() -> int:
    cfg = load_config()
    apply_return_api_overrides(cfg)
    total = 0
    for i in range(20):
        out = sync_pending_details(cfg, kinds=["outbound"], limit_per_kind=200)
        n = (out.get("results") or [{}])[0].get("synced") or 0
        total += n
        log(f"outbound chunk {i} synced={n} total={total}")
        if n == 0:
            break
    r = sync_pending_details(
        cfg, kinds=["sales_return", "purchase_return"], limit_per_kind=500
    )
    log("returns " + json.dumps(r.get("results"), ensure_ascii=False))
    live = sync_live(
        cfg, kinds=["sales_return", "purchase_return"], pagesize=50, detail_limit=30
    )
    log("live_returns " + json.dumps(live.get("results"), ensure_ascii=False))
    Path("/tmp/gjp_fill_done.json").write_text(
        json.dumps(
            {"outbound_synced": total, "returns": r, "live": live},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    log("DONE")
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
