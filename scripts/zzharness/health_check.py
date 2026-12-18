#!/usr/bin/env python3
"""ZZHarness 健康检查 — 真实探测，不猜测。

产出 data/zzharness/status.json，供 AI 智管看板 / 状态面板 / 老板验收使用。

检查项：
  - oMLX 推理服务 :18080（HTTP 真实探测 + 模型列表）
  - ERP 服务 :8765
  - 内存压力 / swap
  - 本地大模型进程数量（初期只允许 1 个驻留）
  - 各模型进程实际 RSS
  - launchd 守护状态
"""
from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "zzharness"
STATUS_FILE = OUT_DIR / "status.json"

OMLX_URL = os.environ.get("ZZHARNESS_OMLX_URL", "http://127.0.0.1:18080")
OMLX_KEY = os.environ.get("OMLX_API_KEY", "sk-omlx-local-coder")
ERP_PORT = int(os.environ.get("ZZHARNESS_ERP_PORT", "8765"))
OMLX_LABEL = "local.qwen3.coder.omlx"


def http_json(url: str, timeout: float = 6.0, headers: dict | None = None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def port_open(port: int, host: str = "127.0.0.1", timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def check_omlx() -> dict:
    out = {"reachable": False, "models": [], "error": None, "engine": None}
    try:
        d = http_json(
            f"{OMLX_URL}/v1/models",
            headers={"Authorization": f"Bearer {OMLX_KEY}"},
        )
        out["reachable"] = True
        out["models"] = [m.get("id") for m in d.get("data", [])]
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
        return out
    # 引擎池真实状态（已加载模型数 / 内存上限）
    try:
        h = http_json(f"{OMLX_URL}/health", timeout=4.0)
        ep = h.get("engine_pool") or {}
        out["engine"] = {
            "model_count": ep.get("model_count"),
            "loaded_count": ep.get("loaded_count"),
            "current_model_memory_gb": round(
                (ep.get("current_model_memory") or 0) / 1024**3, 1
            ),
            "ceiling_gb": round((ep.get("final_ceiling") or 0) / 1024**3, 1),
            "default_model": h.get("default_model"),
            "pid": h.get("pid"),
        }
    except Exception:  # noqa: BLE001
        out["engine"] = None
    return out


def memory_info() -> dict:
    info = {}
    try:
        total = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"]).strip())
        info["total_gb"] = round(total / 1024**3, 1)
    except Exception:  # noqa: BLE001
        pass
    try:
        swap = subprocess.check_output(["sysctl", "vm.swapusage"], text=True)
        m = re.search(r"used = ([\d.]+)M", swap)
        if m:
            info["swap_used_gb"] = round(float(m.group(1)) / 1024, 2)
    except Exception:  # noqa: BLE001
        pass
    try:
        mp = subprocess.check_output(["memory_pressure"], text=True, stderr=subprocess.DEVNULL)
        m = re.search(r"System-wide memory free percentage:\s*(\d+)%", mp)
        if m:
            info["free_percent"] = int(m.group(1))
        lv = re.findall(r"Memory pressure level:\s*(\w+)", mp)
        if lv:
            info["pressure_level"] = lv[-1]
    except Exception:  # noqa: BLE001
        pass
    return info


MODEL_PATTERNS = (
    "llama-server",
    "omlx-server",
    "omlx-cli",
    "mlx_lm.server",
    "mlx-lm",
    "vllm",
)


def model_processes() -> list[dict]:
    """找出本地大模型服务进程及其真实 RSS。"""
    procs = []
    try:
        ps = subprocess.check_output(
            ["ps", "-Ao", "pid=,rss=,comm=,args="],
            text=True,
            errors="replace",
        )
    except Exception:  # noqa: BLE001
        return procs
    for line in ps.splitlines():
        parts = line.strip().split(None, 3)
        if len(parts) < 4:
            continue
        pid, rss_kb, comm, args = parts
        if not any(p in args for p in MODEL_PATTERNS):
            continue
        # 排除本检查脚本自身
        if "health_check.py" in args:
            continue
        try:
            rss_gb = round(int(rss_kb) / 1024**2, 2)
        except ValueError:
            rss_gb = 0.0
        procs.append(
            {
                "pid": int(pid),
                "rss_gb": rss_gb,
                "command": " ".join(args.split()[:6]),
                "is_large": rss_gb >= 8.0,
            }
        )
    return sorted(procs, key=lambda x: -x["rss_gb"])


def launchd_state(label: str) -> dict:
    out = {"loaded": False, "state": None, "pid": None}
    try:
        txt = subprocess.check_output(
            ["launchctl", "print", f"gui/{os.getuid()}/{label}"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        out["loaded"] = True
        m = re.search(r"state = (\w+)", txt)
        if m:
            out["state"] = m.group(1)
        m = re.search(r"pid = (\d+)", txt)
        if m:
            out["pid"] = int(m.group(1))
    except Exception:  # noqa: BLE001
        pass
    return out


def evaluate(omlx: dict, mem: dict, procs: list[dict], ld: dict) -> tuple[str, list[str]]:
    issues = []
    if not omlx["reachable"]:
        issues.append("oMLX 推理服务不可达")
    if not ld["loaded"]:
        issues.append("oMLX launchd 守护未加载（崩溃后不会自动恢复）")
    elif ld["state"] != "running":
        issues.append(f"oMLX launchd 状态异常: {ld['state']}")
    large = [p for p in procs if p["is_large"]]
    if len(large) > 1:
        issues.append(
            "多个大模型同时驻留（初期只允许 1 个）: "
            + ", ".join(f"pid{p['pid']}={p['rss_gb']}GB" for p in large)
        )
    free = mem.get("free_percent")
    if isinstance(free, int) and free < 15:
        issues.append(f"内存可用仅 {free}%，存在压力风险")
    level = mem.get("pressure_level")
    if level in ("warn", "critical"):
        issues.append(f"内存压力等级: {level}")

    if not issues:
        return "ok", issues
    if not omlx["reachable"]:
        return "down", issues
    return "degraded", issues


def log_context() -> dict:
    """从 oMLX 日志解析最近一次请求的 prompt 长度，换算上下文使用比例。"""
    out = {"context_limit": None, "last_prompt_tokens": None, "context_ratio": None}
    try:
        log = Path.home() / ".omlx" / "logs" / "server.log"
        if not log.exists():
            return out
        # 读取尾部 256KB，避免全量读取大日志
        with log.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 262144))
            tail = f.read().decode("utf-8", "replace")
        prompts = re.findall(r"prompt: (\d+)", tail)
        if prompts:
            out["last_prompt_tokens"] = int(prompts[-1])
        limits = re.findall(r'"max_model_len":\s*(\d+)', "")
        # 上下文上限取 oMLX 已知默认模型上限
        out["context_limit"] = 262144
        if out["last_prompt_tokens"] is not None:
            out["context_ratio"] = round(out["last_prompt_tokens"] / 262144, 3)
    except Exception:  # noqa: BLE001
        pass
    return out


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    omlx = check_omlx()
    mem = memory_info()
    procs = model_processes()
    ld = launchd_state(OMLX_LABEL)
    erp = {"reachable": port_open(ERP_PORT), "port": ERP_PORT}
    ctx = log_context()

    overall, issues = evaluate(omlx, mem, procs, ld)

    status = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "overall": overall,
        "issues": issues,
        "omlx": omlx,
        "launchd": ld,
        "erp": erp,
        "memory": mem,
        "model_processes": procs,
        "large_model_count": len([p for p in procs if p["is_large"]]),
        "context": ctx,
    }
    STATUS_FILE.write_text(json.dumps(status, ensure_ascii=False, indent=2))

    icon = {"ok": "🟢", "degraded": "🟠", "down": "🔴"}[overall]
    print(f"{icon} ZZHarness 状态: {overall}")
    print(f"  oMLX :18080   {'✅' if omlx['reachable'] else '❌'} {omlx.get('models')}")
    print(f"  launchd       {'✅' if ld['loaded'] else '❌'} state={ld.get('state')} pid={ld.get('pid')}")
    print(f"  ERP :{ERP_PORT}      {'✅' if erp['reachable'] else '❌'}")
    print(f"  内存可用      {mem.get('free_percent', '?')}%  swap={mem.get('swap_used_gb', '?')}GB")
    print(f"  大模型进程    {status['large_model_count']} 个")
    for p in procs:
        print(f"    - pid{p['pid']} {p['rss_gb']}GB {p['command']}")
    if issues:
        print("  问题:")
        for i in issues:
            print(f"    ! {i}")
    print(f"  → {STATUS_FILE}")
    return 0 if overall == "ok" else (2 if overall == "down" else 1)


if __name__ == "__main__":
    sys.exit(main())
