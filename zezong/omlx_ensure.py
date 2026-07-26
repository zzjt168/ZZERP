"""确保本机 oMLX（:8000）可用；失败时返回可读中文原因。"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

import requests

from .omlx_client import OmlxClient


def _short_err(exc: BaseException | str) -> str:
    s = str(exc)
    if "Connection refused" in s or "Errno 61" in s:
        return "本地大脑未开机（8000端口无服务）"
    if "Max retries" in s or "NewConnectionError" in s:
        return "连不上本地大脑，正在重试或需启动 oMLX"
    if "Failed to establish" in s:
        return "本地大脑未启动"
    if len(s) > 120:
        return s[:100] + "…"
    return s


def ensure_omlx(cfg: dict[str, Any], *, timeout_sec: float = 90.0) -> tuple[bool, str]:
    """检测 → 必要时启动 CLI serve → 再检测。"""
    client = OmlxClient(cfg)
    ok, msg = client.healthy()
    if ok:
        return True, f"已连接 · {msg}"

    # try start
    log_dir = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统") / "_系统"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "omlx-serve-zezong.log"
    model_dir = (cfg.get("llm") or {}).get("model_dir") or "/Users/admin/.omlx/models"
    api_key = (cfg.get("llm") or {}).get("api_key") or "123456"

    try:
        # if something dead on port, ignore; omlx serve will fail loudly in log
        subprocess.Popen(
            [
                "/opt/homebrew/bin/omlx",
                "serve",
                "--model-dir",
                str(model_dir),
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
                "--api-key",
                str(api_key),
                "--log-level",
                "warning",
                "--memory-guard",
                "aggressive",
            ],
            stdout=log_path.open("a", encoding="utf-8"),
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    except Exception as e:  # noqa: BLE001
        return False, f"自动启动失败：{_short_err(e)}（仍可用规则打分）"

    deadline = time.time() + timeout_sec
    last = "启动中…"
    while time.time() < deadline:
        time.sleep(2.0)
        ok, msg = client.healthy()
        if ok:
            return True, f"已自动启动并连接 · {msg}"
        last = _short_err(msg)
        # also probe health without auth noise
        try:
            r = requests.get("http://127.0.0.1:8000/health", timeout=2)
            if r.status_code < 500:
                # server up but models endpoint may need key — treat as connecting
                ok2, msg2 = client.healthy()
                if ok2:
                    return True, f"已连接 · {msg2}"
                last = "服务已起，模型列表读取中…"
        except Exception:  # noqa: BLE001
            pass

    return False, f"等待超时：{last}（仍可用规则打分）"
