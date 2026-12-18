"""ZZHarness 模型守卫 — 初期只允许一个大型本地模型驻留。

规则与具体模型无关：任何模型服务进程（llama-server / omlx-server / mlx / vllm /
ollama）只要 RSS ≥ 8GB 即视为「大型模型」；主推理服务受保护，其余可被清理。
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys

from . import health

PROTECTED_PATTERNS = ("omlx-server",)


def protected_pids() -> set[int]:
    pids: set[int] = set()
    # 受保护的主推理服务：providers 中 role=local-inference 且提供 service_label 的引擎
    for p in health.prov.service_defs():
        if p.get("role") != "local-inference" or not p.get("service_label"):
            continue
        st = health.launchd_state(p["service_label"])
        if st.get("pid"):
            pids.add(int(st["pid"]))
    # 兜底：omlx-server 进程永远不主动清理
    try:
        out = subprocess.check_output(
            ["pgrep", "-f", "omlx-server"], text=True, errors="replace"
        )
        for line in out.splitlines():
            line = line.strip()
            if line.isdigit():
                pids.add(int(line))
    except Exception:  # noqa: BLE001
        pass
    return pids


def inspect() -> dict:
    procs = health.model_processes()
    large = [p for p in procs if p["is_large"]]
    prot = protected_pids()
    extras = [
        p for p in large
        if p["pid"] not in prot and not any(x in p["command"] for x in PROTECTED_PATTERNS)
    ]
    stale_llama = [p for p in procs if "llama-server" in p["command"] and not p["is_large"]]
    return {
        "large_count": len(large),
        "ok": len(large) <= 1,
        "large": large,
        "protected_pids": sorted(prot),
        "extras": extras,
        "stale_llama_servers": stale_llama,
        "processes": procs,
    }


def stop_extras(report: dict | None = None) -> list[int]:
    report = report or inspect()
    stopped: list[int] = []
    for p in report["extras"] + report["stale_llama_servers"]:
        pid = int(p["pid"])
        if pid in report["protected_pids"]:
            continue
        try:
            os.kill(pid, signal.SIGTERM)
            stopped.append(pid)
        except ProcessLookupError:
            pass
        except PermissionError as e:
            print(f"无权限停止 pid={pid}: {e}", file=sys.stderr)
    return stopped


def format_report(r: dict) -> str:
    lines = [
        f"大型模型进程数: {r['large_count']}（规则：≤1）",
        f"受保护 PID: {r['protected_pids'] or '（无）'}",
    ]
    for p in r["processes"]:
        flag = "大型" if p["is_large"] else "小"
        lines.append(f"  [{flag}] pid={p['pid']} {p['rss_gb']}GB {p['command'][:70]}")
    lines.append("✅ 模型驻留符合规则" if r["ok"] else "⚠️ 超过 1 个大型模型驻留，存在内存压力风险")
    if r["stale_llama_servers"]:
        lines.append(f"ℹ️ 发现 {len(r['stale_llama_servers'])} 个残留 llama-server")
    return "\n".join(lines)
