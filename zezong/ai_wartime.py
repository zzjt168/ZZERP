"""AI 战时生产线 · Q3（DEC-0009）

同一目标、不同工位；空闲 24h 自动领 Customer Zero backlog。
"""
from __future__ import annotations

import json
import os
import subprocess
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CENTER = ROOT / "ai-center"
CZ = ROOT / "customer-zero"
RUNTIME = CENTER / "runtime"
DAILY = CENTER / "daily"
BACKLOG = CZ / "backlog" / "BACKLOG.json"
KPI = CENTER / "kpi" / "AI_KPI.json"
ACTIVITY = CENTER / "runtime" / "agent_activity.json"

WARTIME_AGENTS: list[dict[str, Any]] = [
    {
        "id": "chatgpt",
        "account": "agent-chatgpt",
        "name": "AI·ChatGPT",
        "role": "CPO + CAO",
        "kpi": "产品决策完成率",
        "owns": ["review", "decision", "constitution", "architecture", "roadmap"],
        "forbidden": ["large-business-code", "platform-for-platform"],
        "deliverables": ["Daily Review", "DEC", "产品路线", "架构路线"],
    },
    {
        "id": "cursor",
        "account": "agent-cursor",
        "name": "AI·Cursor",
        "role": "Chief Implementation Engineer",
        "kpi": "管家婆替代率",
        "owns": ["sales", "ar", "ap", "invoice", "legal_entity", "four_flows"],
        "forbidden": ["platform-stack", "lane-C-while-A-blocked"],
        "target_replace_pct": 90.0,
    },
    {
        "id": "codex",
        "account": "agent-codex",
        "name": "AI·Codex",
        "role": "Verification Engineer",
        "kpi": "缺陷拦截率",
        "owns": ["verify", "smoke", "case_fields", "four_flow_closure"],
        "forbidden": ["use-chatgpt-account", "ship-known-bug"],
    },
    {
        "id": "claude",
        "account": "agent-claude",
        "name": "AI·Claude",
        "role": "Business Analyst",
        "kpi": "业务优化建议采纳率",
        "owns": ["process_analysis", "improvement_report"],
        "forbidden": ["write-production-code"],
        "deliverables": ["Business Improvement Report"],
    },
    {
        "id": "gemini",
        "account": "agent-gemini",
        "name": "AI·Gemini",
        "role": "Knowledge Research",
        "kpi": "行业研究成果转化率",
        "owns": ["competitor_knowledge"],
        "forbidden": ["copy-features-as-goal"],
        "deliverables": ["Competitor Knowledge"],
    },
    {
        "id": "qwen",
        "account": "agent-qwen",
        "name": "AI·Qwen",
        "role": "中文业务 AI",
        "kpi": "中文知识库完整度",
        "owns": ["zh_finance", "zh_invoice", "four_flows_docs"],
        "forbidden": ["steal-cursor-build"],
        "deliverables": ["中文知识库"],
    },
    {
        "id": "deepseek",
        "account": "agent-deepseek",
        "name": "AI·DeepSeek",
        "role": "Reasoning AI",
        "kpi": "路由推理准确率",
        "owns": ["routing_reason", "business_case_why"],
        "forbidden": ["vague-advice"],
        "deliverables": ["Routing Reasoning"],
    },
    {
        "id": "openclaw",
        "account": "agent-openclaw",
        "name": "AI·OpenClaw",
        "role": "Agent Orchestrator",
        "kpi": "Agent 调度成功率",
        "owns": ["dispatch", "daily_collect", "idle_assign"],
        "forbidden": ["large-business-code"],
    },
    {
        "id": "ollama",
        "account": "agent-ollama",
        "name": "Local·Ollama",
        "role": "24h 值班",
        "kpi": "本地 AI 服务可用率",
        "owns": ["ocr", "embedding", "rag", "search"],
        "forbidden": ["stack-with-comfy-wan", "autoload-32b-while-omlx-warm"],
    },
    {
        "id": "marvis",
        "account": "agent-marvis",
        "name": "AI·Marvis",
        "role": "ERP Clone Engineer + Automation",
        "kpi": "Clone 日打包量 + Hardware Daily 准时率",
        "owns": [
            "erp_clone_capture",
            "page_assets",
            "install_local_ai",
            "model_registry",
            "log_center",
            "perf_monitor",
            "cache_gc",
            "recover_script",
            "hardware_daily",
            "browser_parity",
        ],
        "forbidden": ["core-schema-change", "start-comfy-wan-with-omlx", "screenshot-guess-layout-as-primary"],
        "deliverables": ["page_assets/*", "Hardware Daily Report", "截图证据"],
    },
]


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


def hardware_status() -> dict[str, Any]:
    def _http(url: str) -> bool:
        try:
            urllib.request.urlopen(url, timeout=2)
            return True
        except Exception:  # noqa: BLE001
            return False

    ollama_up = _http("http://127.0.0.1:11434/api/tags")
    omlx_up = False
    try:
        urllib.request.urlopen("http://127.0.0.1:8000/v1/models", timeout=2)
        omlx_up = True
    except Exception as e:  # noqa: BLE001
        omlx_up = "401" in str(e) or "403" in str(e) or "API key" in str(e)

    models: list[str] = []
    if ollama_up:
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
                    models.append(name)
        except Exception:  # noqa: BLE001
            pass

    marvis_daemon = False
    try:
        r = subprocess.run(
            ["launchctl", "print", f"gui/{os.getuid()}/com.tencent.mac.marvis.daemon"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        marvis_daemon = "state = running" in (r.stdout or "")
    except Exception:  # noqa: BLE001
        pass

    return {
        "ollama_up": ollama_up,
        "omlx_up": omlx_up,
        "marvis_daemon": marvis_daemon,
        "ollama_models": models,
        "doc": "ai-center/HARDWARE_CAPACITY.md",
        "boot": "bash scripts/local_ai_wartime_boot.sh",
    }


def load_backlog() -> dict[str, Any]:
    return _read_json(BACKLOG, {"items": []})


def next_backlog_item(agent: str) -> dict[str, Any] | None:
    items = [i for i in (load_backlog().get("items") or []) if i.get("status") == "open"]
    items = [i for i in items if agent in (i.get("agent_roles") or [])]
    items.sort(key=lambda x: -int(x.get("priority") or 0))
    return items[0] if items else None


def claim_backlog_item(item_id: str, agent: str) -> dict[str, Any]:
    data = load_backlog()
    found = None
    for it in data.get("items") or []:
        if it.get("id") == item_id:
            it["status"] = "claimed"
            it["claimed_by"] = agent
            it["claimed_at"] = _now()
            found = it
            break
    if not found:
        return {"ok": False, "error": f"not found: {item_id}"}
    data["updated_at"] = _day()
    _write_json(BACKLOG, data)
    act = _read_json(ACTIVITY, {"agents": {}})
    agents = act.setdefault("agents", {})
    agents[agent] = {"last_task_at": _now(), "last_item": item_id, "source": "auto_or_manual_claim"}
    act["updated_at"] = _now()
    _write_json(ACTIVITY, act)
    return {"ok": True, "item": found}


def idle_check(*, hours: float = 24.0, auto_claim: bool = True) -> dict[str, Any]:
    """Rule-002：连续 hours 无活动且无当日日报 → 可自动领最高优 backlog。"""
    act = _read_json(ACTIVITY, {"agents": {}})
    agents_act = act.get("agents") or {}
    cutoff = datetime.now() - timedelta(hours=hours)
    day_dir = DAILY / _day()
    results = []
    for a in WARTIME_AGENTS:
        aid = a["id"]
        daily_file = day_dir / f"{aid}.md"
        has_daily = daily_file.is_file()
        last_s = (agents_act.get(aid) or {}).get("last_task_at")
        idle = True
        if has_daily:
            idle = False
        if last_s:
            try:
                last = datetime.strptime(last_s, "%Y-%m-%d %H:%M")
                if last >= cutoff:
                    idle = False
            except ValueError:
                pass
        row: dict[str, Any] = {
            "agent": aid,
            "role": a["role"],
            "idle": idle,
            "has_daily": has_daily,
            "last_task_at": last_s,
        }
        if idle:
            nxt = next_backlog_item(aid)
            row["suggested"] = nxt
            if auto_claim and nxt:
                claim = claim_backlog_item(str(nxt["id"]), aid)
                row["auto_claim"] = claim
        results.append(row)
    out = {
        "ok": True,
        "updated_at": _now(),
        "rule": "RULE-002-idle-24h",
        "hours": hours,
        "auto_claim": auto_claim,
        "results": results,
        "idle_count": sum(1 for r in results if r.get("idle")),
    }
    _write_json(RUNTIME / "wartime_idle.json", out)
    return out


def ensure_daily_stubs() -> list[str]:
    """为当日缺日报的工位建 stub（不覆盖已有）。"""
    day = _day()
    d = DAILY / day
    d.mkdir(parents=True, exist_ok=True)
    created = []
    for a in WARTIME_AGENTS:
        p = d / f"{a['id']}.md"
        if p.is_file():
            continue
        body = (
            f"# {a['name']} · 日报 · {day}\n\n"
            f"```yaml\nagent: {a['id']}\nrole: {a['role']}\ndate: {day}\nlane: A\n"
            f"goal: Customer Zero · 替代管家婆\n```\n\n"
            f"## 今天做了什么（对准总目标）\n\n- （待填）\n\n"
            f"## 对替代率 / 业务覆盖的贡献\n\n- （待填）\n\n"
            f"## 阻塞 / 需 CPO 裁决\n\n- 无\n\n"
            f"## 明天领什么\n\n- 见 backlog / idle-check\n"
        )
        p.write_text(body, encoding="utf-8")
        created.append(str(p.relative_to(ROOT)))
    return created


def build_wartime_snapshot() -> dict[str, Any]:
    from .customer_zero import build_replace_snapshot

    replace = build_replace_snapshot(write=False)
    kpis = _read_json(KPI, {})
    backlog = load_backlog()
    open_items = [i for i in (backlog.get("items") or []) if i.get("status") == "open"]
    claimed = [i for i in (backlog.get("items") or []) if i.get("status") == "claimed"]
    snap = {
        "ok": True,
        "updated_at": _now(),
        "schema": "zzerp-wartime-v1",
        "q3_goal": "泽众集团脱离管家婆稳定运行 ZZERP",
        "north_star": "今天又替代了管家婆哪些真实业务",
        "rule_idle": "RULE-002：24h 无任务自动领 Customer Zero 最高优待办",
        "ssot": "ai-center/WARTIME_Q3.md",
        "agents": WARTIME_AGENTS,
        "kpis": kpis.get("kpis") or [],
        "replace_rate": (replace.get("replace_rate") or {}),
        "cursor_target": "73.1% → 90%+",
        "backlog": {
            "open": len(open_items),
            "claimed": len(claimed),
            "top": sorted(open_items, key=lambda x: -int(x.get("priority") or 0))[:5],
        },
        "daily_dir": f"ai-center/daily/{_day()}/",
        "boss_weekly": "ai-center/weekly/ — 替代率曲线，不看代码",
        "hardware": hardware_status(),
    }
    _write_json(RUNTIME / "wartime.json", snap)
    _write_json(RUNTIME / "agents.json", {
        "updated_at": _now(),
        "ssot": "ai-center/WARTIME_Q3.md + AGENTS.md",
        "mode": "wartime_q3",
        "agents": WARTIME_AGENTS,
        "rule": "同一目标不同工位；禁止重复劳动；空闲领 CZ backlog",
    })
    return snap
