#!/usr/bin/env python3
"""定时增量：网页列表 + 空明细（不依赖 Excel 导出）。

LaunchAgent / cron:
  PYTHONPATH=. /path/to/.venv/bin/python -m zezong.gjp_auto_sync
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

# allow `python scripts/...` and `python -m`
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from zezong.config import load_config
from zezong.gjp_one_click import incremental_sync

LOG = Path("/tmp/gjp_auto_sync.log")


def main() -> int:
    cfg = load_config()
    started = datetime.now().isoformat(timespec="seconds")
    result = incremental_sync(cfg)
    line = f"{started} ok={result.get('ok')} {result.get('summary')}\n"
    print(line, end="", flush=True)
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line)
            f.write(json.dumps({"coverage": result.get("coverage")}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    try:
        (hub / "_系统" / "last_auto_sync.json").write_text(
            json.dumps(
                {
                    "at": started,
                    "ok": result.get("ok"),
                    "summary": result.get("summary"),
                    "coverage": result.get("coverage"),
                    "pending": result.get("pending"),
                    "live": {
                        "ok": (result.get("live") or {}).get("ok"),
                        "results": (result.get("live") or {}).get("results"),
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError:
        pass
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
