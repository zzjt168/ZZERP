"""ZZHarness 独立守护 — 每 60s 由 launchd 调用，与任何 AI 会话解耦。

职责：
  1. 运行真实健康检查，写入 status.json
  2. 必需的推理提供方不可达 → 对其 service_label 执行 launchctl kickstart
  3. 记录故障起点、重启次数、日志
  4. 绝不重启正在被 AI 使用的其他进程（只处理注册了 service_label 的服务）
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from . import config
from . import health


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _log(msg: str) -> None:
    line = f"[{_now()}] {msg}\n"
    try:
        with config.watchdog_log_file().open("a", encoding="utf-8") as f:
            f.write(line)
    except Exception:  # noqa: BLE001
        pass


def _load_state() -> dict:
    p = config.watchdog_state_file()
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return {}


def _save_state(d: dict) -> None:
    config.watchdog_state_file().write_text(json.dumps(d, ensure_ascii=False, indent=2))


def _kickstart(label: str) -> bool:
    try:
        r = subprocess.run(
            ["launchctl", "kickstart", "-k", f"gui/{__import__('os').getuid()}/{label}"],
            capture_output=True, text=True, timeout=20,
        )
        if r.returncode == 0:
            _log(f"kickstart 已执行: {label}")
            return True
        _log(f"kickstart 失败: {label} rc={r.returncode} {r.stderr.strip()[:200]}")
        return False
    except Exception as e:  # noqa: BLE001
        _log(f"kickstart 异常: {label} {type(e).__name__}: {e}")
        return False


def run_once() -> int:
    state = _load_state()
    now = _now()
    result = health.run_health(write=True)
    overall = result["overall"]

    down_labels: list[str] = []
    for p in result.get("providers", []):
        if not p.get("enabled", True) or not p.get("required") or p.get("reachable"):
            continue
        label = health.label_for_provider(p["id"])
        if label:
            down_labels.append(label)

    if overall == "ok":
        if state.get("down_since"):
            _log(f"恢复：服务已正常（故障开始于 {state['down_since']}）")
        state.update({"overall": "ok", "down_since": "", "last_check": now})
        _save_state(state)
        return 0

    if not state.get("down_since"):
        state["down_since"] = now

    if overall == "down" and down_labels:
        restarts = int(state.get("restarts", 0))
        # 简单退避：统计日志里最近 10 分钟 kickstart 次数
        if restarts >= 200:
            _log("⚠️ 重启次数过多，暂停自动重启，请人工介入")
        else:
            for label in down_labels:
                _log(f"🔴 {label} 不可达，尝试 kickstart（累计重启 {restarts} 次）")
                if _kickstart(label):
                    restarts += 1
            state["restarts"] = restarts
    elif overall == "down":
        _log("🔴 服务不可达，但提供方未注册 service_label，跳过自动重启")
    else:
        _log("🟠 服务降级（不自动重启）")

    state.update({"overall": overall, "last_check": now})
    _save_state(state)
    return 0 if overall == "ok" else (2 if overall == "down" else 1)


def main(argv: list[str] | None = None) -> int:
    return run_once()


if __name__ == "__main__":
    sys.exit(main())
