#!/usr/bin/env python3
"""定时增量：网页列表 + 空明细（不依赖 Excel 导出）。

LaunchAgent / cron:
  PYTHONPATH=. /path/to/.venv/bin/python -m zezong.gjp_auto_sync
"""
from __future__ import annotations

import fcntl
import json
import os
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

# 低优先级，避免抢占前台资源
# LaunchAgent plist 已设 Nice=20；os.nice 在 macOS LaunchAgent 上下文中可能因
# SIP/entitlement 限制失败（PermissionError），不影响实际功能
try:
    os.nice(19)
except PermissionError:
    pass

# allow `python scripts/...` and `python -m`
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from zezong.config import load_config
from zezong.gjp_one_click import incremental_sync

LOG = Path("/tmp/gjp_auto_sync.log")
LOCK_FILE = "/tmp/gjp_auto_sync.lock"
LOCK_MAX_AGE = 7200  # 2 小时，超过视为僵尸锁


def _acquire_lock() -> bool:
    """尝试获取锁文件。已有锁且不超过 2h 返回 False；僵尸锁强制获取。"""
    lock_path = Path(LOCK_FILE)
    if lock_path.exists():
        age = time.time() - lock_path.stat().st_mtime
        if age < LOCK_MAX_AGE:
            return False
        # 僵尸锁，删掉重来
        lock_path.unlink(missing_ok=True)
    lock_path.write_text(str(os.getpid()))
    return True


def _release_lock() -> None:
    Path(LOCK_FILE).unlink(missing_ok=True)


def _timeout_handler(signum, frame):
    raise TimeoutError("gjp_auto_sync 运行超过 10 分钟，强制终止")


def main() -> int:
    if not _acquire_lock():
        print(f"[SKIP] 锁文件存在且未过期，跳过 {datetime.now().isoformat(timespec='seconds')}")
        return 0

    # 总超时 10 分钟
    signal.signal(signal.SIGALRM, _timeout_handler)
    signal.alarm(600)

    try:
        cfg = load_config()
        started = datetime.now().isoformat(timespec="seconds")

        t0 = time.time()
        result = incremental_sync(cfg)
        elapsed = time.time() - t0
        print(f"[TIMING] incremental_sync 耗时 {elapsed:.1f}s")

        line = f"{started} ok={result.get('ok')} {result.get('summary')}\n"
        print(line, end="", flush=True)
        try:
            with LOG.open("a", encoding="utf-8") as f:
                f.write(line)
                f.write(json.dumps({"coverage": result.get("coverage")}, ensure_ascii=False) + "\n")
                f.write(json.dumps({"elapsed_sec": round(elapsed, 1)}, ensure_ascii=False) + "\n")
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
    except TimeoutError:
        print(f"[TIMEOUT] gjp_auto_sync 超过 10 分钟上限，已终止")
        return 1
    finally:
        signal.alarm(0)  # 取消闹钟
        _release_lock()


if __name__ == "__main__":
    raise SystemExit(main())
