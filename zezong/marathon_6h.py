#!/usr/bin/env python3
"""6 小时能力迭代回路：体检 → 记日志 →（可扩展自动修）。

  PYTHONPATH=. python -m zezong.marathon_6h --hours 6 --interval 600
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timedelta
from pathlib import Path

from .capability_audit import run_audit
from .config import load_config

LOG_DIR_NAME = "gjp_parity"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=6)
    ap.add_argument("--interval", type=int, default=600, help="秒")
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    log_dir = hub / "_系统" / LOG_DIR_NAME
    log_dir.mkdir(parents=True, exist_ok=True)
    md = Path(__file__).resolve().parents[1] / "docs" / "MARATHON_6H.md"
    deadline = datetime.now() + timedelta(hours=args.hours)
    tick = 0
    lines = [
        f"# 能力迭代长跑（开始 {datetime.now().isoformat(timespec='minutes')}）",
        "",
        "> 目标：啃到可停租门槛（见 docs/REPLACE_READY_GATE.md）；每拍体检。",
        "",
    ]
    while True:
        tick += 1
        r = run_audit(cfg)
        snap = {
            "tick": tick,
            "at": r.get("at"),
            "scores": r.get("scores"),
            "e2e_ok": (r.get("e2e") or {}).get("ok"),
            "boss_line": r.get("boss_line"),
        }
        (log_dir / f"cap_tick_{tick:03d}.json").write_text(
            json.dumps(snap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        line = (
            f"- tick{tick} {r.get('at')} e2e={'OK' if snap['e2e_ok'] else 'FAIL'} "
            f"stock={'OK' if (r.get('e2e_stock') or {}).get('ok') else 'FAIL'} "
            f"menu={snap['scores'].get('menu_live_pct')}% "
            f"ops={snap['scores'].get('self_billing_ops')} "
            f"replace={snap['scores'].get('replace_ready')} "
            f"| {snap['boss_line']}"
        )
        print(line, flush=True)
        lines.append(line)
        md.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if args.once or datetime.now() >= deadline:
            lines.append("")
            lines.append(f"结束 {datetime.now().isoformat(timespec='minutes')} · 共 {tick} 拍")
            md.write_text("\n".join(lines) + "\n", encoding="utf-8")
            break
        time.sleep(max(30, args.interval))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
