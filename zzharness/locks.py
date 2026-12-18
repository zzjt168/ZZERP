"""ZZHarness 跨进程互斥锁 — 防止多 AI 同时推理/同时部署。

两个约定锁（也可自定义）：
    inference-slot  本地推理槽位（默认占位 TTL 300s）
    deploy          生产发布锁（串行部署，TTL 900s）

实现：基于文件原子创建 + 过期/进程存活校验；死进程持有的锁可被安全接管。
不使用 fcntl，避免同进程多线程/子进程重复 flock 语义问题。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import config

DEFAULT_TTL = {
    "inference-slot": 300,
    "deploy": 900,
}


def lock_path(name: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
    return config.locks_dir() / f"{safe}.lock"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:  # noqa: BLE001
        return False


def _read(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return None


def _is_stale(info: dict | None, now: float) -> bool:
    if info is None:
        return True
    if float(info.get("expires_at", 0)) <= now:
        return True
    if info.get("watch_pid"):
        pid = info.get("pid")
        if pid is not None and not _alive(int(pid)):
            return True
    return False


def acquire(name: str, owner: str, *, wait: float = 0.0, ttl: float | None = None,
            watch_pid: bool = False) -> dict:
    """获取锁；成功返回锁信息，失败抛 RuntimeError。wait>0 时轮询等待。"""
    if ttl is None:
        ttl = DEFAULT_TTL.get(name, 300)
    p = lock_path(name)
    owner = owner or config.actor()
    deadline = time.time() + max(0.0, wait)
    while True:
        now = time.time()
        if p.exists():
            info = _read(p)
            if _is_stale(info, now):
                try:
                    p.unlink()
                except FileNotFoundError:
                    pass
            else:
                if time.time() >= deadline:
                    raise RuntimeError(
                        f"锁 {name} 被占用: owner={info.get('owner')} pid={info.get('pid')} "
                        f"过期时间={time.strftime('%H:%M:%S', time.localtime(info.get('expires_at', 0)))}"
                    )
                time.sleep(0.25)
                continue
        try:
            fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            continue
        info = {
            "name": name,
            "owner": owner,
            "pid": os.getpid(),
            "acquired_at": now,
            "expires_at": now + float(ttl),
            "ttl": float(ttl),
            "watch_pid": bool(watch_pid),
        }
        with os.fdopen(fd, "w") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
        return info


def release(name: str, owner: str | None = None, *, force: bool = False) -> bool:
    p = lock_path(name)
    if not p.exists():
        return False
    info = _read(p) or {}
    if not force and owner and info.get("owner") and info["owner"] != owner:
        raise PermissionError(f"锁 {name} 属于 {info['owner']}，不是 {owner}（可用 --force）")
    try:
        p.unlink()
        return True
    except FileNotFoundError:
        return False


def list_locks() -> list[dict]:
    now = time.time()
    out = []
    for p in sorted(config.locks_dir().glob("*.lock")):
        info = _read(p) or {"name": p.stem, "corrupt": True}
        info["stale"] = _is_stale(info if not info.get("corrupt") else None, now)
        info["age_s"] = round(now - float(info.get("acquired_at", now)), 1)
        out.append(info)
    return out
