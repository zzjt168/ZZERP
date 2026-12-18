"""ZZHarness 健康检查 — 真实探测，不猜测。

产出 data/zzharness/status.json。
检查项全部与模型/工具无关：提供方由 providers.json 决定，系统检查复用操作系统原生能力。
"""
from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import time
from pathlib import Path

from . import config
from . import providers as prov

MODEL_PATTERNS = (
    "llama-server",
    "omlx-server",
    "omlx-cli",
    "mlx_lm.server",
    "mlx-lm",
    "vllm",
    "ollama",
)

LARGE_MODEL_GB = 8.0

# 允许通过 launchd 守护的推理服务标签（由 providers 注册表决定，不绑定具体模型）
SERVICE_LABELS = ()


def service_labels() -> list[str]:
    labels = []
    for p in prov.service_defs():
        lbl = p.get("service_label")
        if lbl and lbl not in labels:
            labels.append(lbl)
    return labels


def label_for_provider(provider_id: str) -> str | None:
    return prov.label_for_provider(provider_id)


def memory_info() -> dict:
    info = {}
    system = platform.system()
    if system == "Darwin":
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
            mp = subprocess.check_output(
                ["memory_pressure"], text=True, stderr=subprocess.DEVNULL
            )
            m = re.search(r"System-wide memory free percentage:\s*(\d+)%", mp)
            if m:
                info["free_percent"] = int(m.group(1))
            lv = re.findall(r"Memory pressure level:\s*(\w+)", mp)
            if lv:
                info["pressure_level"] = lv[-1]
        except Exception:  # noqa: BLE001
            pass
    elif system == "Linux":
        try:
            meminfo = Path("/proc/meminfo").read_text()
            total = int(re.search(r"MemTotal:\s+(\d+)", meminfo).group(1))
            avail = int(re.search(r"MemAvailable:\s+(\d+)", meminfo).group(1))
            info["total_gb"] = round(total / 1024**2, 1)
            info["free_percent"] = int(avail * 100 / total)
        except Exception:  # noqa: BLE001
            pass
    return info


def model_processes() -> list[dict]:
    """列出本地模型服务进程及真实 RSS（不依赖特定模型）。"""
    procs = []
    try:
        ps = subprocess.check_output(
            ["ps", "-Ao", "pid=,rss=,comm=,args="], text=True, errors="replace"
        )
    except Exception:  # noqa: BLE001
        return procs
    for line in ps.splitlines():
        parts = line.strip().split(None, 3)
        if len(parts) < 4:
            continue
        pid, rss_kb, _comm, args = parts
        if not any(pat in args for pat in MODEL_PATTERNS):
            continue
        if "zzharness" in args or "health_check" in args:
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
                "is_large": rss_gb >= LARGE_MODEL_GB,
            }
        )
    return sorted(procs, key=lambda x: -x["rss_gb"])


def launchd_state(label: str) -> dict:
    out = {"label": label, "loaded": False, "state": None, "pid": None}
    if platform.system() != "Darwin":
        return out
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


def context_info() -> dict:
    """可选：解析本地推理日志中的上下文使用（oMLX 日志存在时）。"""
    out = {"source": None, "context_limit": None, "last_prompt_tokens": None, "context_ratio": None}
    log = Path.home() / ".omlx" / "logs" / "server.log"
    if not log.exists():
        return out
    try:
        with log.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 262144))
            tail = f.read().decode("utf-8", "replace")
        prompts = re.findall(r"prompt: (\d+)", tail)
        if prompts:
            out["source"] = str(log)
            out["last_prompt_tokens"] = int(prompts[-1])
            out["context_limit"] = 262144
            out["context_ratio"] = round(out["last_prompt_tokens"] / out["context_limit"], 3)
    except Exception:  # noqa: BLE001
        pass
    return out


def evaluate(provider_results: list[dict], mem: dict, procs: list[dict], svc: list[dict]):
    issues: list[str] = []
    required_down = False
    for r in provider_results:
        if not r.get("enabled", True):
            continue
        if r.get("required") and not r.get("reachable"):
            issues.append(f"提供方 {r['id']}（{r.get('role')}）不可达: {r.get('error')}")
            required_down = True

    for s in svc:
        if s["label"] in service_labels() and s["loaded"] is False:
            issues.append(f"launchd 守护未加载: {s['label']}")
        elif s["loaded"] and s["state"] not in (None, "running"):
            issues.append(f"launchd 状态异常 {s['label']}: {s['state']}")

    large = [p for p in procs if p["is_large"]]
    if len(large) > 1:
        issues.append(
            "多个大模型同时驻留（规则 ≤1）: "
            + ", ".join(f"pid{p['pid']}={p['rss_gb']}GB" for p in large)
        )
    free = mem.get("free_percent")
    if isinstance(free, int) and free < 15:
        issues.append(f"内存可用仅 {free}%")
    if mem.get("pressure_level") in ("warn", "critical"):
        issues.append(f"内存压力等级: {mem['pressure_level']}")

    if required_down:
        return "down", issues
    if issues:
        return "degraded", issues
    return "ok", issues


def run_health(write: bool = True) -> dict:
    provider_defs = prov.load_providers()
    results = [prov.check_provider(p) for p in provider_defs]
    mem = memory_info()
    procs = model_processes()
    svc = [launchd_state(lbl) for lbl in service_labels()]
    ctx = context_info()

    overall, issues = evaluate(results, mem, procs, svc)

    status = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "overall": overall,
        "issues": issues,
        "providers": results,
        "services": svc,
        "memory": mem,
        "model_processes": procs,
        "large_model_count": len([p for p in procs if p["is_large"]]),
        "context": ctx,
        "harness_version": __import__("zzharness").__version__,
    }
    if write:
        config.status_file().write_text(json.dumps(status, ensure_ascii=False, indent=2))
    return status


def format_status(s: dict) -> str:
    icon = {"ok": "🟢", "degraded": "🟠", "down": "🔴"}.get(s["overall"], "⚪")
    lines = [f"{icon} ZZHarness 状态: {s['overall']}"]
    for p in s.get("providers", []):
        state = "✅" if p["reachable"] else "❌"
        models = ""
        if p.get("detail", {}).get("models"):
            models = " " + str([m["id"] for m in p["detail"]["models"]])
        lines.append(f"  {p['id']:<8} {state} role={p.get('role')}{models}")
    for sv in s.get("services", []):
        mark = "✅" if sv["loaded"] else "❌"
        lines.append(f"  launchd  {mark} {sv['label']} state={sv.get('state')} pid={sv.get('pid')}")
    mem = s.get("memory", {})
    lines.append(
        f"  内存可用 {mem.get('free_percent', '?')}%  swap={mem.get('swap_used_gb', '?')}GB"
    )
    lines.append(f"  大模型进程 {s.get('large_model_count', 0)} 个")
    for p in s.get("model_processes", []):
        lines.append(f"    - pid{p['pid']} {p['rss_gb']}GB {p['command']}")
    ctx = s.get("context", {})
    if ctx.get("context_ratio") is not None:
        lines.append(
            f"  最近上下文 {round(ctx['context_ratio']*100)}% ({ctx['last_prompt_tokens']})"
        )
    if s.get("issues"):
        lines.append("  问题:")
        for i in s["issues"]:
            lines.append(f"    ! {i}")
    return "\n".join(lines)
