"""确保本机本地 LLM 可用；默认不自动拉起 oMLX（避让双暖 / 抢内存）。

探测顺序与 LocalLlmClient 一致：gateway(:18080) → Unsloth(:1234) → 可选 oMLX。
仅当 llm.enable_omlx_autostart=true 时才尝试启动 /opt/homebrew/bin/omlx。
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

import requests

from .local_llm_client import LocalLlmClient


def _short_err(exc: BaseException | str) -> str:
    s = str(exc)
    if "Connection refused" in s or "Errno 61" in s:
        return "本地大脑未开机（网关/Unsloth 均无服务）"
    if "Max retries" in s or "NewConnectionError" in s:
        return "连不上本地大脑，正在重试或需启动 Unsloth/网关"
    if "Failed to establish" in s:
        return "本地大脑未启动"
    if len(s) > 120:
        return s[:100] + "…"
    return s


def ensure_local_llm(cfg: dict[str, Any], *, timeout_sec: float = 90.0) -> tuple[bool, str]:
    """检测统一网关 / Unsloth；可选才启动 oMLX。"""
    client = LocalLlmClient(cfg)
    ok, msg = client.healthy()
    if ok:
        return True, f"已连接 · {msg}"

    llm = cfg.get("llm") or {}
    if not llm.get("enable_omlx_autostart"):
        return False, f"{_short_err(msg)}（未开启 oMLX 自动启动；请用 Unsloth :1234 或起 llama-swap :18080）"

    log_dir = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统") / "_系统"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "omlx-serve-zezong.log"
    model_dir = llm.get("model_dir") or "/Users/admin/.omlx/models"
    api_key = llm.get("api_key") or "123456"

    try:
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
        return False, f"自动启动 oMLX 失败：{_short_err(e)}（仍可用规则打分）"

    deadline = time.time() + timeout_sec
    last = "启动中…"
    while time.time() < deadline:
        time.sleep(2.0)
        ok, msg = client.healthy()
        if ok:
            return True, f"已自动启动并连接 · {msg}"
        last = _short_err(msg)
        try:
            r = requests.get("http://127.0.0.1:8000/health", timeout=2)
            if r.status_code < 500:
                ok2, msg2 = client.healthy()
                if ok2:
                    return True, f"已连接 · {msg2}"
                last = "服务已起，模型列表读取中…"
        except Exception:  # noqa: BLE001
            pass

    return False, f"等待超时：{last}（仍可用规则打分）"


# 旧名兼容
ensure_omlx = ensure_local_llm
