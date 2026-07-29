"""AI Factory · 算力工厂（DEC-0010）

四层：云端思考 / 本地生产 / 视觉 / 自动化。
老板看 Hardware Daily + AIOps 四指标，不用登录终端。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CENTER = ROOT / "ai-center"
FACTORY = CENTER / "factory"
RUNTIME = CENTER / "runtime"
REGISTRY = FACTORY / "MODEL_REGISTRY.json"
REPORTS = FACTORY / "reports"
BENCH = FACTORY / "benchmarks"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _day() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _http_ok(url: str) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return True, f"http_{r.status}"
    except Exception as e:  # noqa: BLE001
        s = str(e)
        if "401" in s or "403" in s or "API key" in s or "authentication" in s.lower():
            return True, "auth_required"
        return False, s[:120]


def discover_models() -> dict[str, Any]:
    reg = _read_json(REGISTRY, {})
    ollama_ok, ollama_note = _http_ok("http://127.0.0.1:11434/api/tags")
    omlx_ok, omlx_note = _http_ok("http://127.0.0.1:8000/v1/models")
    found: list[str] = []
    if ollama_ok:
        try:
            r = subprocess.run(
                ["/opt/homebrew/bin/ollama", "list"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            for line in (r.stdout or "").splitlines()[1:]:
                name = line.split()[0] if line.strip() else ""
                if name:
                    found.append(name)
        except Exception:  # noqa: BLE001
            pass
    disc = {
        "updated_at": _now(),
        "ollama": {"up": ollama_ok, "note": ollama_note, "models": found},
        "omlx": {"up": omlx_ok, "note": omlx_note},
        "registry": reg,
    }
    _write_json(FACTORY / "discovery_latest.json", disc)
    _write_json(RUNTIME / "model_registry.json", {"updated_at": _now(), "discovered": found, "registry": reg})
    return disc


def _mem_stats() -> dict[str, Any]:
    out: dict[str, Any] = {"ram_gb": None, "free_pages_est_gb": None}
    try:
        r = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=3)
        out["ram_gb"] = round(int((r.stdout or "0").strip()) / (1024**3), 1)
    except Exception:  # noqa: BLE001
        pass
    try:
        r = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=3)
        free = 0
        page = 16384
        for line in (r.stdout or "").splitlines():
            if "page size of" in line:
                try:
                    page = int(line.split("page size of")[-1].split()[0])
                except Exception:  # noqa: BLE001
                    pass
            if line.startswith("Pages free:"):
                free = int(line.split(":")[1].strip().rstrip("."))
        out["free_pages_est_gb"] = round(free * page / (1024**3), 1)
    except Exception:  # noqa: BLE001
        pass
    return out


def _disk_stats() -> dict[str, Any]:
    try:
        u = shutil.disk_usage("/")
        return {
            "total_gb": round(u.total / (1024**3), 1),
            "used_gb": round(u.used / (1024**3), 1),
            "free_gb": round(u.free / (1024**3), 1),
            "used_pct": round(100.0 * u.used / u.total, 1),
        }
    except Exception:  # noqa: BLE001
        return {}


def _cpu_brand() -> str:
    try:
        r = subprocess.run(
            ["sysctl", "-n", "machdep.cpu.brand_string"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        return (r.stdout or "").strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def _service_flags() -> dict[str, Any]:
    from .ai_wartime import hardware_status

    hw = hardware_status()
    return {
        "ollama": bool(hw.get("ollama_up")),
        "omlx": bool(hw.get("omlx_up")),
        "marvis_daemon": bool(hw.get("marvis_daemon")),
        "models": hw.get("ollama_models") or [],
    }


def hardware_daily_report() -> dict[str, Any]:
    """老板可读：Hardware Daily Report。"""
    disc = discover_models()
    svc = _service_flags()
    mem = _mem_stats()
    disk = _disk_stats()
    models = list(svc.get("models") or [])
    idle: list[str] = []
    if not svc["ollama"]:
        idle.append("ollama")
    if not svc["omlx"]:
        idle.append("omlx")
    if not svc["marvis_daemon"]:
        idle.append("marvis")
    if not any("nomic-embed" in m for m in models):
        idle.append("embed_model")

    recs: list[str] = []
    if idle:
        recs.append("空闲/异常：" + ", ".join(idle) + " → 跑 wartime --hardware 或找 Marvis")
    if (disk.get("free_gb") or 999) < 50:
        recs.append("磁盘剩余 <50GB，建议清模型缓存")
    if (mem.get("free_pages_est_gb") or 999) < 8:
        recs.append("可用内存偏低，勿再加载 32B / 勿开 Wan")
    if not recs:
        recs.append("工厂健康：保持 L1+L2；视觉任务另开 VISION 窗口并先卸 oMLX")

    healthy = (not idle) and (mem.get("free_pages_est_gb") or 0) >= 8
    report = {
        "ok": True,
        "schema": "zzerp-hardware-daily-v1",
        "date": _day(),
        "updated_at": _now(),
        "title": "Hardware Daily Report",
        "cpu": _cpu_brand(),
        "gpu": "Apple M3 Ultra (unified · Metal)",
        "memory": mem,
        "disk": disk,
        "temperature": "n/a_via_cli_v1",
        "running_models": models,
        "services": {
            "ollama": svc["ollama"],
            "omlx": svc["omlx"],
            "marvis": svc["marvis_daemon"],
        },
        "idle_services": idle,
        "recommendation": recs,
        "discovery": {
            "ollama_up": disc.get("ollama", {}).get("up"),
            "omlx_up": disc.get("omlx", {}).get("up"),
        },
        "boss_one_liner": (
            f"工厂{'健康' if healthy else '需关注'} · "
            f"内存余约 {mem.get('free_pages_est_gb')}GB · "
            f"盘余 {disk.get('free_gb')}GB · "
            f"模型 {len(models)} 个在册"
        ),
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    _write_json(REPORTS / f"hardware_{_day()}.json", report)
    _write_json(RUNTIME / "hardware_daily.json", report)
    md = [
        f"# Hardware Daily Report · {_day()}",
        "",
        f"> {report['boss_one_liner']}",
        "",
        f"- CPU: {report['cpu']}",
        f"- GPU: {report['gpu']}",
        f"- Memory free≈ {mem.get('free_pages_est_gb')} GB / {mem.get('ram_gb')} GB",
        f"- Disk free {disk.get('free_gb')} GB ({disk.get('used_pct')}% used)",
        f"- Services: ollama={svc['ollama']} omlx={svc['omlx']} marvis={svc['marvis_daemon']}",
        f"- Models: {', '.join(models) or '—'}",
        f"- Idle: {', '.join(idle) or '无'}",
        "",
        "## Recommendation",
        "",
    ]
    for r in recs:
        md.append(f"- {r}")
    md += ["", f"_生成 {_now()} · `python scripts/ai_center.py factory --hardware-report`_", ""]
    (REPORTS / f"hardware_{_day()}.md").write_text("\n".join(md), encoding="utf-8")
    return report


def aiops_metrics() -> dict[str, Any]:
    """四指标：可用率 / 利用率 / 延迟 / CZ 支撑率（v1 诚实估算）。"""
    svc = _service_flags()
    checks = [svc["ollama"], svc["omlx"], svc["marvis_daemon"]]
    availability = round(100.0 * sum(1 for x in checks if x) / max(len(checks), 1), 1)

    util_parts: list[int] = []
    if svc["omlx"]:
        util_parts.append(40)
    if svc["ollama"]:
        util_parts.append(25)
    if any("nomic-embed" in m for m in (svc.get("models") or [])):
        util_parts.append(15)
    utilization = min(100.0, float(sum(util_parts)))

    latency_ms = None
    try:
        t0 = datetime.now()
        urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2)
        latency_ms = round((datetime.now() - t0).total_seconds() * 1000, 1)
    except Exception:  # noqa: BLE001
        latency_ms = None

    cz_support = None
    try:
        from .customer_zero import build_replace_snapshot, load_ai_usage_today

        rr = (build_replace_snapshot(write=False).get("replace_rate") or {}).get("overall_pct")
        usage = load_ai_usage_today() or {}
        tasks = int((usage.get("totals") or {}).get("tasks_auto_completed") or 0)
        cz_support = round(min(100.0, float(rr or 0) * 0.7 + min(tasks, 20) * 1.5), 1)
    except Exception:  # noqa: BLE001
        cz_support = None

    metrics = {
        "ok": True,
        "schema": "zzerp-aiops-metrics-v1",
        "updated_at": _now(),
        "availability_pct": availability,
        "utilization_pct": utilization,
        "latency_ms_ollama_tags": latency_ms,
        "customer_zero_support_pct": cz_support,
        "honest": "v1 探针估算；完整请求级延迟/Token 成本待 Benchmark 工位补齐",
        "boss_one_liner": (
            f"可用率 {availability}% · 利用率 {utilization}% · "
            f"延迟 {latency_ms if latency_ms is not None else '—'}ms · "
            f"CZ支撑 {cz_support if cz_support is not None else '—'}%"
        ),
    }
    _write_json(RUNTIME / "aiops.json", metrics)
    _write_json(FACTORY / "aiops_latest.json", metrics)
    return metrics


FACTORY_ROLES: list[dict[str, Any]] = [
    {
        "id": "rag",
        "account": "agent-rag",
        "name": "RAG Engineer",
        "layer": "local_produce",
        "kpi": "知识新鲜度 / 冲突清零率",
        "owns": ["ingest", "version_index", "conflict_detect", "handbook_sync"],
        "forbidden": ["stale_kb_silent"],
    },
    {
        "id": "benchmark",
        "account": "agent-benchmark",
        "name": "Benchmark Engineer",
        "layer": "automation",
        "kpi": "模型动态分配命中率",
        "owns": ["daily_bench", "recommend_router"],
        "forbidden": ["fixed_model_dogma"],
    },
    {
        "id": "aiops",
        "account": "agent-aiops",
        "name": "AIOps",
        "layer": "automation",
        "kpi": "工厂可用率",
        "owns": ["availability", "utilization", "latency", "cz_support"],
        "forbidden": ["feature_dev", "business_coding"],
        "permanent": True,
    },
]


def build_factory_snapshot() -> dict[str, Any]:
    hw = hardware_daily_report()
    ops = aiops_metrics()
    disc = _read_json(FACTORY / "discovery_latest.json", {})
    snap = {
        "ok": True,
        "updated_at": _now(),
        "schema": "zzerp-ai-factory-v1",
        "ssot": "ai-center/AI_FACTORY.md",
        "principle": "任何硬件不能空闲，任何 AI 不能空闲——分车道吃满 M3 Ultra",
        "north_star": "提高管家婆真实替代率，直到泽众集团稳定脱离管家婆",
        "layers": {
            "L1_cloud_think": ["chatgpt", "claude", "gemini"],
            "L2_local_produce": ["omlx", "qwen", "deepseek", "nomic-embed"],
            "L3_vision": ["comfyui_cold", "ocr", "pdf"],
            "L4_automation": ["marvis", "openclaw", "aiops", "rag", "benchmark"],
        },
        "new_roles": FACTORY_ROLES,
        "hardware_daily": hw,
        "aiops": ops,
        "discovery": {
            "ollama_models": (disc.get("ollama") or {}).get("models"),
            "ollama_up": (disc.get("ollama") or {}).get("up"),
            "omlx_up": (disc.get("omlx") or {}).get("up"),
        },
        "marvis_install_queue": [
            "统一模型注册中心",
            "统一日志中心",
            "性能监控",
            "模型缓存管理",
            "一键恢复脚本",
        ],
        "boss_home": {
            "factory_health": hw.get("boss_one_liner"),
            "aiops": ops.get("boss_one_liner"),
        },
    }
    _write_json(RUNTIME / "ai_factory.json", snap)
    return snap


def collect_logs() -> dict[str, Any]:
    script = ROOT / "scripts" / "ai_factory_logs_collect.sh"
    r = subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=60)
    return {
        "ok": r.returncode == 0,
        "stdout": (r.stdout or "").strip(),
        "stderr": (r.stderr or "").strip()[:500],
    }


def benchmark_stub() -> dict[str, Any]:
    """每日同题对比骨架（真实多厂商调用待接密钥）。"""
    day = _day()
    prompt = "客户重庆乾美历史100%走泽连，本次拟开泽众票，应否拦截？给出主体与理由。"
    row = {
        "date": day,
        "prompt": prompt,
        "status": "stub",
        "candidates": ["chatgpt", "claude", "gemini", "qwen", "deepseek"],
        "metrics": ["accuracy", "latency_ms", "tokens", "cost_usd"],
        "recommendation": "待接 API 后自动填写；本地可先跑 qwen/deepseek",
        "updated_at": _now(),
    }
    BENCH.mkdir(parents=True, exist_ok=True)
    _write_json(BENCH / f"{day}.json", row)
    return row
