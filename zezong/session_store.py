"""登录会话存储：滑动续期 + 落盘（重启不掉线）。

之前 `SealMobileHandler.sessions` 是纯内存 dict：没有 TTL，但进程一重启（部署 / systemctl restart / 崩溃拉起 /
推库停服）所有人的 token 立刻失效，前端收到 401 就跳登录页——现场表现为「用着用着掉登录」。
这里保持 dict 式接口（`get` / `[]=` / `in` / `pop`），让 handler 里原有写法不用改：

- 滑动续期：每次 `get` 命中就刷新 last_seen；空闲超过 IDLE_SEC（默认 7 天）失效；自创建起超过 MAX_SEC（默认 30 天）必须重登。
- 落盘：默认 `<仓库>/data/zz_sessions.local.json`（`*.local.json` 已被 .gitignore 覆盖，文件权限 0600；
  不在 `_系统/` 资料库三文件里，推库不会覆盖它）。重启后读回，仍按 TTL 过滤。last_seen 刷新最多每 30 秒写一次盘。
- 环境变量：ZZERP_SESSION_FILE（路径）、ZZERP_SESSION_IDLE_SEC、ZZERP_SESSION_MAX_SEC；文件不可写时退化为纯内存，不影响登录。
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_IDLE_SEC = 7 * 24 * 3600
DEFAULT_MAX_SEC = 30 * 24 * 3600
FLUSH_EVERY_SEC = 30.0


def _env_int(name: str, default: int) -> int:
    try:
        v = int(str(os.environ.get(name, "")).strip() or default)
    except ValueError:
        return default
    return v if v > 0 else default


class SessionStore:
    def __init__(
        self,
        path: Path | str | None = None,
        idle_sec: int | None = None,
        max_sec: int | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        env_path = os.environ.get("ZZERP_SESSION_FILE", "").strip()
        self.path: Path | None = Path(path) if path else (Path(env_path) if env_path else ROOT / "data" / "zz_sessions.local.json")
        self.idle_sec = idle_sec or _env_int("ZZERP_SESSION_IDLE_SEC", DEFAULT_IDLE_SEC)
        self.max_sec = max_sec or _env_int("ZZERP_SESSION_MAX_SEC", DEFAULT_MAX_SEC)
        self._clock = clock
        self._lock = threading.Lock()
        self._data: dict[str, dict[str, Any]] = {}
        self._last_flush = 0.0
        self._load()

    # ---- dict 式接口（handler 原有写法） ----
    def get(self, token: str, default: str | None = None) -> str | None:
        if not token:
            return default
        now = self._clock()
        with self._lock:
            rec = self._data.get(token)
            if rec is None:
                return default
            if self._expired(rec, now):
                del self._data[token]
                self._flush_locked(now, force=True)
                return default
            rec["seen"] = now
            self._flush_locked(now)
            return str(rec["user"])

    def __setitem__(self, token: str, user: str) -> None:
        now = self._clock()
        with self._lock:
            self._data[token] = {"user": user, "created": now, "seen": now}
            self._prune_locked(now)
            self._flush_locked(now, force=True)

    def __contains__(self, token: object) -> bool:
        return isinstance(token, str) and self.get(token) is not None

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def pop(self, token: str, default: str | None = None) -> str | None:
        with self._lock:
            rec = self._data.pop(token, None)
            if rec is None:
                return default
            self._flush_locked(self._clock(), force=True)
            return str(rec["user"])

    # ---- 内部 ----
    def _expired(self, rec: dict[str, Any], now: float) -> bool:
        return now - float(rec.get("seen", 0)) > self.idle_sec or now - float(rec.get("created", 0)) > self.max_sec

    def _prune_locked(self, now: float) -> None:
        for t in [t for t, r in self._data.items() if self._expired(r, now)]:
            del self._data[t]

    def _load(self) -> None:
        if not self.path:
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        now = self._clock()
        if not isinstance(raw, dict):
            return
        for tok, rec in raw.items():
            if isinstance(tok, str) and isinstance(rec, dict) and rec.get("user") and not self._expired(rec, now):
                self._data[tok] = {"user": str(rec["user"]), "created": float(rec.get("created", now)), "seen": float(rec.get("seen", now))}

    def _flush_locked(self, now: float, force: bool = False) -> None:
        if not self.path:
            return
        if not force and now - self._last_flush < FLUSH_EVERY_SEC:
            return
        self._last_flush = now
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            # 目录不可写等：退化为纯内存，登录照常
            self.path = None
