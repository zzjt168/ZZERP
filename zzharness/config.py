"""ZZHarness 路径与环境配置。

所有路径每次调用时解析（不缓存），便于测试通过环境变量覆盖：
    ZZ_HARNESS_DATA      运行时数据目录（默认 <repo>/data/zzharness）
"""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def data_dir() -> Path:
    p = os.environ.get("ZZ_HARNESS_DATA")
    d = Path(p).expanduser() if p else REPO_ROOT / "data" / "zzharness"
    d.mkdir(parents=True, exist_ok=True)
    return d


def status_file() -> Path:
    return data_dir() / "status.json"


def watchdog_state_file() -> Path:
    return data_dir() / "watchdog_state.json"


def watchdog_log_file() -> Path:
    return data_dir() / "watchdog.log"


def providers_file() -> Path:
    return data_dir() / "providers.json"


def tasks_dir() -> Path:
    d = data_dir() / "tasks"
    d.mkdir(parents=True, exist_ok=True)
    return d


def locks_dir() -> Path:
    d = data_dir() / "locks"
    d.mkdir(parents=True, exist_ok=True)
    return d


def workers_dir() -> Path:
    d = data_dir() / "workers"
    d.mkdir(parents=True, exist_ok=True)
    return d


def launch_agents_dir() -> Path:
    return Path.home() / "Library" / "LaunchAgents"


def actor() -> str:
    """当前操作者（AI 工具/代理名），用于任务历史与锁归属审计。"""
    return (
        os.environ.get("ZZ_AGENT")
        or os.environ.get("OPENCODE_AGENT")
        or os.environ.get("CLAUDE_AGENT")
        or os.environ.get("CODEX_AGENT")
        or "unknown"
    )
