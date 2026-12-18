"""ZZHarness 工作者登记 — 任何 AI 会话都通过统一入口登记心跳。

用途：
  - 看板显示「当前有多少个 AI 会话在干活、各自在做什么任务」
  - 会话异常消失后心跳超时，可被清理（prune）
  - 不依赖特定 AI 工具：Claude Code / OpenCode / Cursor / Codex / 本地脚本 均可登记
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import config

DEFAULT_STALE_SECONDS = 300


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def _worker_path(wid: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in wid)
    return config.workers_dir() / f"{safe}.json"


def _pid_alive(pid: int | None) -> bool:
    if pid is None:
        return True
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:  # noqa: BLE001
        return False


def register(agent: str, name: str = "", task_id: str = "", *, pid: int | None = None) -> dict:
    pid = os.getpid() if pid is None else pid
    wid = f"{agent}-{pid}"
    info = {
        "id": wid,
        "agent": agent,
        "name": name,
        "task_id": task_id,
        "pid": pid,
        "started_at": _now(),
        "last_seen": _now(),
        "last_seen_ts": time.time(),
    }
    _worker_path(wid).write_text(json.dumps(info, ensure_ascii=False, indent=2))
    return info


def heartbeat(wid: str) -> dict | None:
    p = _worker_path(wid)
    if not p.exists():
        return None
    info = json.loads(p.read_text())
    info["last_seen"] = _now()
    info["last_seen_ts"] = time.time()
    p.write_text(json.dumps(info, ensure_ascii=False, indent=2))
    return info


def list_workers(stale_after: float = DEFAULT_STALE_SECONDS) -> list[dict]:
    now = time.time()
    out = []
    for p in sorted(config.workers_dir().glob("*.json")):
        try:
            info = json.loads(p.read_text())
        except Exception:  # noqa: BLE001
            continue
        age = now - float(info.get("last_seen_ts", 0))
        info["age_s"] = round(age, 1)
        dead = not _pid_alive(info.get("pid"))
        # 进程已退出但刚登记（<30s）时不算过期，避免一次性 CLI 登记立刻变陈旧
        info["stale"] = age > stale_after or (dead and age > 30)
        out.append(info)
    return out


def prune(stale_after: float = DEFAULT_STALE_SECONDS) -> int:
    n = 0
    for w in list_workers(stale_after):
        if w["stale"]:
            try:
                _worker_path(w["id"]).unlink()
                n += 1
            except FileNotFoundError:
                pass
    return n


def remove(wid: str) -> bool:
    p = _worker_path(wid)
    if p.exists():
        p.unlink()
        return True
    return False
