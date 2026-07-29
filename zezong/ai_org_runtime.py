"""AI Organization Runtime · 机器可读组织层（TASK-CHATGPT-0002）

Markdown 给人看；JSON 给 AI 读。
所有 AI 启动应先：context → architecture → knowledge → decisions → risk → memory。
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CENTER = ROOT / "ai-center"
RUNTIME = CENTER / "runtime"
TASKS = CENTER / "tasks"
STAGES = ("open", "claimed", "review", "testing", "done")

RUNTIME_FILES = (
    "agents.json",
    "tasks.json",
    "reviews.json",
    "memory.json",
    "risk.json",
    "board.json",
    "context.json",
    "decisions.json",
)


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


def _parse_front(text: str) -> dict[str, str]:
    m = re.search(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        m2 = re.search(r"```yaml\n(.*?)\n```", text, re.S)
        raw = m2.group(1) if m2 else ""
    else:
        raw = m.group(1)
    out: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def ensure_runtime_dirs() -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (CENTER / "knowledge").mkdir(parents=True, exist_ok=True)
    (CENTER / "architecture").mkdir(parents=True, exist_ok=True)
    (CENTER / "memory" / "lessons").mkdir(parents=True, exist_ok=True)
    (CENTER / "decisions").mkdir(parents=True, exist_ok=True)
    (CENTER / "reviews" / "objects").mkdir(parents=True, exist_ok=True)


# ── Agents ──────────────────────────────────────────────────────────────

DEFAULT_AGENTS: list[dict[str, Any]] = [
    {
        "id": "cursor",
        "account": "agent-cursor",
        "name": "AI·Cursor",
        "role": "施工",
        "owns": ["code", "absorb", "ui"],
        "forbidden": ["org-knowledge-primary"],
    },
    {
        "id": "codex",
        "account": "agent-codex",
        "name": "AI·Codex",
        "role": "本地执行",
        "owns": ["test", "smoke", "fix"],
        "forbidden": ["use-chatgpt-account"],
    },
    {
        "id": "chatgpt",
        "account": "agent-chatgpt",
        "name": "AI·ChatGPT",
        "role": "CAO · Architecture Brain",
        "owns": ["architecture", "knowledge", "review", "risk", "memory", "decision"],
        "forbidden": ["large-business-code"],
    },
    {
        "id": "claude",
        "account": "agent-claude",
        "name": "AI·Claude",
        "role": "Research",
        "owns": ["research"],
        "forbidden": ["steal-cursor-build"],
    },
    {
        "id": "marvis",
        "account": "agent-marvis",
        "name": "AI·Marvis",
        "role": "Automation",
        "owns": ["browser", "screenshot", "cron"],
        "forbidden": ["core-schema-change"],
    },
    {
        "id": "qclaw",
        "account": "agent-qclaw",
        "name": "AI·QClaw",
        "role": "Crawler",
        "owns": ["crawl", "vps"],
        "forbidden": [],
    },
]


def sync_agents() -> dict[str, Any]:
    ensure_runtime_dirs()
    try:
        from .ai_wartime import WARTIME_AGENTS, build_wartime_snapshot

        build_wartime_snapshot()
        data = {
            "updated_at": _now(),
            "ssot": "ai-center/WARTIME_Q3.md + AGENTS.md",
            "mode": "wartime_q3",
            "agents": WARTIME_AGENTS,
            "rule": "同一目标不同工位；禁止重复劳动；24h空闲领 CZ backlog",
        }
    except Exception:  # noqa: BLE001
        data = {
            "updated_at": _now(),
            "ssot": "ai-center/AGENTS.md",
            "agents": DEFAULT_AGENTS,
            "rule": "禁止重复劳动；认领前读 AGENTS + knowledge/INDEX",
        }
    _write_json(RUNTIME / "agents.json", data)
    return data


# ── Tasks ───────────────────────────────────────────────────────────────

def sync_tasks() -> dict[str, Any]:
    ensure_runtime_dirs()
    items: list[dict[str, Any]] = []
    by_status: dict[str, int] = {s: 0 for s in STAGES}
    for stage in STAGES:
        for p in sorted((TASKS / stage).glob("TASK-*.md")):
            meta = _parse_front(p.read_text(encoding="utf-8"))
            tid = meta.get("id") or p.stem
            row = {
                "id": tid,
                "title": meta.get("title") or p.stem,
                "status": stage,
                "kind": meta.get("kind") or "",
                "owner": meta.get("owner") or "",
                "priority": meta.get("priority") or "",
                "created_at": meta.get("created_at") or "",
                "path": str(p.relative_to(ROOT)),
            }
            items.append(row)
            by_status[stage] = by_status.get(stage, 0) + 1
    data = {"updated_at": _now(), "counts": by_status, "tasks": items}
    _write_json(RUNTIME / "tasks.json", data)
    return data


# ── Reviews (objects) ───────────────────────────────────────────────────

def sync_reviews() -> dict[str, Any]:
    ensure_runtime_dirs()
    objs_dir = CENTER / "reviews" / "objects"
    items: list[dict[str, Any]] = []
    for p in sorted(objs_dir.glob("*.json")):
        j = _read_json(p, {})
        if isinstance(j, dict) and j.get("task"):
            items.append(j)
    # 兼容旧 md reviews：仅登记索引，不假装有完整 object
    md_only = []
    for p in sorted((CENTER / "reviews").glob("*.md")):
        tid = p.stem
        if not any(x.get("task") == tid for x in items):
            md_only.append({"task": tid, "path": f"reviews/{p.name}", "format": "markdown-legacy"})
    data = {
        "updated_at": _now(),
        "reviews": items,
        "markdown_legacy": md_only,
        "schema": {
            "task": "TASK-xxxx",
            "files": [],
            "risk": [],
            "impact": [],
            "need_tests": [],
            "verdict": "pass|revise|block",
            "reviewer": "chatgpt",
        },
    }
    _write_json(RUNTIME / "reviews.json", data)
    return data


def write_review_object(obj: dict[str, Any]) -> Path:
    ensure_runtime_dirs()
    tid = str(obj.get("task") or "UNKNOWN")
    path = CENTER / "reviews" / "objects" / f"{tid}.json"
    obj = dict(obj)
    obj.setdefault("updated_at", _now())
    _write_json(path, obj)
    sync_reviews()
    return path


# ── Memory + Lessons ────────────────────────────────────────────────────

def sync_memory() -> dict[str, Any]:
    ensure_runtime_dirs()
    index = CENTER / "memory" / "INDEX.md"
    lines: list[str] = []
    if index.is_file():
        for line in index.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s.startswith("- "):
                lines.append(s[2:].strip())
    lessons_path = CENTER / "memory" / "lessons.json"
    if not lessons_path.is_file():
        _write_json(
            lessons_path,
            {
                "updated_at": _now(),
                "lessons": [
                    {
                        "id": "L-001",
                        "topic": "overview",
                        "dont": "直接改 dashboard 里的 KPI 算法",
                        "do": "改 zezong/gjp_kpi.py::overview_kpi，再由 dashboard 调用",
                        "reason": "影响利润/成本/费用口径；概况≠列表合计",
                        "risk_stars": 4,
                        "refs": ["docs/gjp-learning/OVERVIEW_KPI_SSOT.md", "R-001"],
                    },
                    {
                        "id": "L-002",
                        "topic": "gjp_session",
                        "dont": "只存 jwtToken",
                        "do": "落盘 JWTModelToken（CDP sessionStorage.loginInfo）",
                        "reason": "否则 RetCode -1，吸收失败",
                        "risk_stars": 5,
                        "refs": ["R-006"],
                    },
                    {
                        "id": "L-003",
                        "topic": "replace_ready",
                        "dont": "对外宣称停租 / replace_ready=100",
                        "do": "以 capability_audit + REPLACE_READY_GATE 为准；真人试用周过后再谈",
                        "reason": "误停租 = 业务事故",
                        "risk_stars": 5,
                        "refs": ["R-002", "docs/REPLACE_READY_GATE.md"],
                    },
                    {
                        "id": "L-004",
                        "topic": "ai_accounts",
                        "dont": "混用 Codex/Cursor/老板账号施工",
                        "do": "各自 agent-* / AI·* 登录",
                        "reason": "贡献失真、责任不清",
                        "risk_stars": 3,
                        "refs": ["R-005"],
                    },
                    {
                        "id": "L-005",
                        "topic": "ai_org",
                        "dont": "把组织知识只写在聊天里",
                        "do": "回写 ai-center/knowledge + runtime JSON",
                        "reason": "多 AI 无法共享；会重复解释",
                        "risk_stars": 4,
                        "refs": ["DEC-0001", "DEC-0002"],
                    },
                ],
            },
        )
    lessons = _read_json(lessons_path, {"lessons": []})
    data = {
        "updated_at": _now(),
        "daily_lines": lines[:40],
        "lessons": lessons.get("lessons") if isinstance(lessons, dict) else [],
        "lessons_path": "ai-center/memory/lessons.json",
    }
    _write_json(RUNTIME / "memory.json", data)
    return data


# ── Risk ────────────────────────────────────────────────────────────────

def sync_risk() -> dict[str, Any]:
    ensure_runtime_dirs()
    path = CENTER / "risk" / "RISK_REGISTER.md"
    risks: list[dict[str, str]] = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.startswith("| R-"):
                continue
            parts = [c.strip() for c in line.strip("|").split("|")]
            if len(parts) < 5:
                continue
            risks.append(
                {
                    "id": parts[0],
                    "topic": parts[1],
                    "status": parts[2],
                    "owner": parts[3],
                    "mitigation": parts[4],
                }
            )
    data = {
        "updated_at": _now(),
        "risks": risks,
        "open": [r for r in risks if r.get("status") == "open"],
        "ssot": "ai-center/risk/RISK_REGISTER.md",
    }
    _write_json(RUNTIME / "risk.json", data)
    return data


# ── Decisions ───────────────────────────────────────────────────────────

DEFAULT_DECISIONS: list[dict[str, Any]] = [
    {
        "id": "DEC-0001",
        "at": "2026-07-27",
        "decision": "采用 ai-center/ 为 AI 组织接口；ChatGPT 任组织层",
        "owner": "ChatGPT",
        "reason": "老板不当传话筒；共享真相面",
        "must_not_violate": ["绕过 ai-center 用聊天当任务权威"],
    },
    {
        "id": "DEC-0002",
        "at": "2026-07-27",
        "decision": "建立 AI Organization Runtime（JSON 给 AI，Markdown 给人）",
        "owner": "ChatGPT",
        "reason": "静态文档不足以支撑多 AI 自治开发",
        "must_not_violate": ["只改 md 不同步 runtime JSON", "把业务码塞进 ai-center/"],
    },
    {
        "id": "DEC-GJP-COPY",
        "at": "2026-07-27",
        "decision": "100% 复制管家婆交互与布局（无感切换）",
        "owner": "Boss",
        "reason": "降低培训成本；员工不用重新学位置",
        "must_not_violate": ["擅自发明不同菜单位置/开单流程", "为“更好看”破坏对齐"],
    },
    {
        "id": "DEC-SSOT-HANDBOOK",
        "at": "2026-07-26",
        "decision": "docs/泽众ERP技术手册系统逆向重构.md 为公司应用技术指南唯一 SSOT",
        "owner": "Boss+Cursor",
        "reason": "禁止平行总手册打架",
        "must_not_violate": ["另起总手册 v2", "知识与手册冲突不回写"],
    },
    {
        "id": "DEC-NO-FAKE-CUTOVER",
        "at": "2026-07-27",
        "decision": "replace_ready<100 禁止对外宣布正式停租",
        "owner": "Boss",
        "reason": "误停租是业务事故",
        "must_not_violate": ["对外宣称已停租", "跳过真人试用周"],
    },
    {
        "id": "DEC-0003",
        "at": "2026-07-28",
        "decision": "建立 AI Native / Project Brain（第五层 Intelligence）；实体用稳定 UUID；Merge 前必须回答四问",
        "owner": "ChatGPT",
        "reason": "共享机器可理解工程知识，不是共享 Markdown",
        "must_not_violate": [
            "AI 启动只读 README 不读 brain.json",
            "用文件名代替 entity UUID 作为跨 AI 引用",
            "答不出四问仍 Merge",
        ],
    },
    {
        "id": "DEC-0004",
        "at": "2026-07-28",
        "decision": "ZZERP 定位为 AI Native Business OS；卖 AI 员工不是卖 ERP；六层含 AI Employees；永远先服务泽众",
        "owner": "Boss+ChatGPT",
        "reason": "商业价值差一个数量级；ERP 只是第一步",
        "must_not_violate": [
            "以功能数量定义产品价值",
            "未服务好泽众就对外售卖喧宾夺主",
            "助手级工具包装成 AI 员工对外收费",
            "另起与 docs/VISION.md 冲突的平行愿景",
        ],
    },
    {
        "id": "DEC-0005",
        "at": "2026-07-28",
        "decision": "进入 Product Native；建立 product/ 产品化层与产品宪法；泽众是第一位客户不是唯一客户",
        "owner": "ChatGPT",
        "reason": "决定卖软件还是卖项目；功能登记/多租户/可替换 AI/可配置收费",
        "must_not_violate": [
            "违反 product/CONSTITUTION.md",
            "新功能不进 FEATURE_REGISTRY",
            "行业逻辑写死进 zezong 内核",
            "为当前方便做成不可百企复用的泽众专用死结",
        ],
    },
    {
        "id": "DEC-0006",
        "at": "2026-07-28",
        "decision": "PHASE 4 Customer Zero；ChatGPT=CPO+CAO；Measurable AI Native ERP；停止堆架构层；代码必须带 ROI",
        "owner": "ChatGPT",
        "reason": "最大风险是为了未来设计未来；成交/续费靠可量化价值",
        "must_not_violate": [
            "继续加无成交贡献的架构层",
            "合入模块无 customer-zero/roi 卡片",
            "把泽众只当内部用户不当第一客户",
            "优先 Marketplace 规模化而忽视 Customer Zero",
        ],
    },
    {
        "id": "DEC-0007",
        "at": "2026-07-28",
        "decision": "集团经营用 Multi Legal Entity，不是 Multi Tenant；Business Case 中心；四流合一可报警；禁止备注当主体路由",
        "owner": "ChatGPT+Boss",
        "reason": "一个老板多法人是民企常态；管业务走对，不只管账记对；与管家婆分水岭",
        "must_not_violate": [
            "把泽众/泽连/港源拆成互不可见租户",
            "用备注『泽连发』代替 Entity Routing",
            "先做凭证再补 Business Case / Legal Entity",
            "四流合一只写口号不落异常中心",
        ],
    },
    {
        "id": "DEC-0008",
        "at": "2026-07-28",
        "decision": "Project Rule-001：70% Customer Zero / 30% 产品+平台；主 KPI=管家婆替代率+Business Coverage；Q3 唯一目标=不依赖管家婆稳定跑 ZZERP；不下平台 TASK-0008",
        "owner": "ChatGPT+Boss",
        "reason": "底层能力已够；再堆框架则业务价值变慢；先替换经营方式再复制再卖",
        "must_not_violate": [
            "精力倒置成平台优先",
            "以 Smoke/代码覆盖率当老板主 KPI",
            "无泳道 A 价值时继续加 Brain/Runtime/SDK 层",
            "宣称可停租但 replace_ready 未到 100",
        ],
    },
    {
        "id": "DEC-0009",
        "at": "2026-07-28",
        "decision": "AI 战时生产线：同一目标不同工位；KPI 按工位推 Customer Zero；Rule-002 24h空闲自动领 backlog；日报/周报制度",
        "owner": "ChatGPT",
        "reason": "AI 不要空闲，但不要做同一件事；共同产出=替代管家婆真实业务",
        "must_not_violate": [
            "多 AI 抢同一任务",
            "为平台而平台",
            "以代码量当 KPI",
            "24h 无任务仍不领 Customer Zero 待办",
        ],
    },
    {
        "id": "DEC-0010",
        "at": "2026-07-28",
        "decision": "升级为 AI Factory 四层：云端思考/本地生产/视觉独立/自动化+AIOps；Marvis=Automation Engineer；新增 RAG与Benchmark；老板看 Hardware Daily",
        "owner": "ChatGPT+Boss",
        "reason": "吃满 M3 Ultra 但分车道；硬件与 AI 皆不可空闲；共同目标仍是管家婆替代率",
        "must_not_violate": [
            "视觉 Wan 与 oMLX 同载",
            "用云端模型占本机 GPU 叙事",
            "无健康日报仍要求老板登终端查",
            "固定模型分配拒绝 Benchmark 动态推荐",
        ],
    },
    {
        "id": "DEC-0011",
        "at": "2026-07-28",
        "decision": "ERP Clone Pipeline：弃截图猜布局；Render HTML→page_assets→Vue；Clone Accuracy KPI；Marvis=ERP Clone Engineer",
        "owner": "ChatGPT",
        "reason": "源码复刻效率数量级高于截图猜；长期资产是 JSON+prompt",
        "must_not_violate": [
            "以截图+AI猜布局作为默认主路径",
            "只收藏 HTML 不产 fields/components/prompt",
            "无 Clone Accuracy 仍凭感觉说一比一",
        ],
    },
]


def sync_decisions() -> dict[str, Any]:
    ensure_runtime_dirs()
    log_path = CENTER / "decisions" / "DECISION_LOG.json"
    existing = _read_json(log_path, None)
    if not isinstance(existing, dict) or not existing.get("decisions"):
        data = {"updated_at": _now(), "decisions": DEFAULT_DECISIONS}
        _write_json(log_path, data)
    else:
        data = existing
        data["updated_at"] = _now()
        # 合并缺省 id
        have = {d.get("id") for d in data.get("decisions") or []}
        for d in DEFAULT_DECISIONS:
            if d["id"] not in have:
                data["decisions"].append(d)
        _write_json(log_path, data)
    _write_json(RUNTIME / "decisions.json", data)
    # 人也要一份
    md_lines = [
        "# Decision Log",
        "",
        "> 机器 SSOT：`decisions/DECISION_LOG.json` · runtime 镜像 `runtime/decisions.json`",
        "> Cursor **不得违反** must_not_violate。",
        "",
    ]
    for d in data.get("decisions") or []:
        md_lines.append(f"## {d.get('id')} · {d.get('at')}")
        md_lines.append("")
        md_lines.append(f"- **决定**：{d.get('decision')}")
        md_lines.append(f"- **Owner**：{d.get('owner')}")
        md_lines.append(f"- **Reason**：{d.get('reason')}")
        bans = d.get("must_not_violate") or []
        if bans:
            md_lines.append("- **禁止违反**：")
            for b in bans:
                md_lines.append(f"  - {b}")
        md_lines.append("")
    (CENTER / "decisions" / "DECISION_LOG.md").write_text("\n".join(md_lines), encoding="utf-8")
    return data


# ── Knowledge graph + Dependency graph ──────────────────────────────────

def ensure_graphs() -> dict[str, Any]:
    ensure_runtime_dirs()
    kg_path = CENTER / "knowledge" / "graph.json"
    if not kg_path.is_file():
        kg = {
            "updated_at": _now(),
            "nodes": [
                {"id": "overview", "type": "feature", "label": "概况"},
                {"id": "gjp_kpi", "type": "module", "path": "zezong/gjp_kpi.py"},
                {"id": "overview_kpi", "type": "fn", "path": "zezong/gjp_kpi.py::overview_kpi"},
                {"id": "dashboard", "type": "fn", "path": "zezong/erp_store.py::dashboard"},
                {"id": "overview_api", "type": "api", "path": "GET /api/erp/overview"},
                {"id": "overview_ui", "type": "ui", "path": "zezong/static/gjp_web.html#panelOverview"},
                {"id": "sales_analysis", "type": "feature", "label": "销售分析"},
                {"id": "sales_pure_kpi", "type": "fn", "path": "zezong/gjp_kpi.py::sales_pure_kpi"},
                {"id": "analysis_api", "type": "api", "path": "GET /api/erp/analysis"},
                {"id": "gjp_bill_sync", "type": "module", "path": "zezong/gjp_bill_sync.py"},
                {"id": "erp_store", "type": "module", "path": "zezong/erp_store.py"},
                {"id": "ai_org", "type": "feature", "label": "AI Organization"},
                {"id": "ai_center", "type": "dir", "path": "ai-center/"},
                {"id": "ai_org_runtime", "type": "module", "path": "zezong/ai_org_runtime.py"},
            ],
            "edges": [
                {"from": "overview", "to": "gjp_kpi", "rel": "uses"},
                {"from": "gjp_kpi", "to": "overview_kpi", "rel": "defines"},
                {"from": "overview_kpi", "to": "dashboard", "rel": "called_by"},
                {"from": "dashboard", "to": "overview_api", "rel": "serves"},
                {"from": "overview_api", "to": "overview_ui", "rel": "renders"},
                {"from": "sales_analysis", "to": "sales_pure_kpi", "rel": "uses"},
                {"from": "sales_pure_kpi", "to": "analysis_api", "rel": "serves"},
                {"from": "gjp_bill_sync", "to": "erp_store", "rel": "writes"},
                {"from": "erp_store", "to": "dashboard", "rel": "owns"},
                {"from": "erp_store", "to": "sales_analysis", "rel": "owns"},
                {"from": "ai_org", "to": "ai_center", "rel": "lives_in"},
                {"from": "ai_org", "to": "ai_org_runtime", "rel": "runtime"},
            ],
        }
        _write_json(kg_path, kg)
    else:
        kg = _read_json(kg_path, {})

    dep_path = CENTER / "architecture" / "dependency_graph.json"
    if not dep_path.is_file():
        dep = {
            "updated_at": _now(),
            "note": "改一处 → 影响哪里。Architecture Guard / impact 查询用。",
            "nodes": [
                "zezong/gjp_bill_sync.py",
                "zezong/erp_store.py",
                "zezong/gjp_kpi.py",
                "zezong/erp_api.py",
                "zezong/static/gjp_web.html",
                "zezong/static/gjp_web.css",
                "overview",
                "reports",
                "sales_analysis",
                "ai-center/",
                "zezong/ai_org_runtime.py",
                "scripts/ai_center.py",
            ],
            "edges": [
                {"from": "zezong/gjp_bill_sync.py", "to": "zezong/erp_store.py", "impact": "high"},
                {"from": "zezong/erp_store.py", "to": "overview", "impact": "high"},
                {"from": "zezong/erp_store.py", "to": "reports", "impact": "medium"},
                {"from": "zezong/erp_store.py", "to": "sales_analysis", "impact": "high"},
                {"from": "zezong/gjp_kpi.py", "to": "overview", "impact": "critical"},
                {"from": "zezong/gjp_kpi.py", "to": "sales_analysis", "impact": "critical"},
                {"from": "zezong/erp_api.py", "to": "zezong/static/gjp_web.html", "impact": "high"},
                {"from": "overview", "to": "zezong/static/gjp_web.html", "impact": "high"},
                {"from": "sales_analysis", "to": "zezong/static/gjp_web.html", "impact": "high"},
                {"from": "zezong/ai_org_runtime.py", "to": "ai-center/", "impact": "high"},
                {"from": "scripts/ai_center.py", "to": "ai-center/", "impact": "high"},
                {"from": "scripts/ai_center.py", "to": "zezong/ai_org_runtime.py", "impact": "high"},
            ],
        }
        _write_json(dep_path, dep)
    else:
        dep = _read_json(dep_path, {})

    _write_json(RUNTIME / "knowledge_graph.json", kg)
    _write_json(RUNTIME / "dependency_graph.json", dep)
    return {"knowledge": kg, "dependency": dep}


def graph_search(topic: str) -> dict[str, Any]:
    ensure_graphs()
    kg = _read_json(CENTER / "knowledge" / "graph.json", {})
    t = (topic or "").strip().lower()
    nodes = [n for n in (kg.get("nodes") or []) if t in str(n.get("id", "")).lower() or t in str(n.get("label", "")).lower() or t in str(n.get("path", "")).lower()]
    ids = {n["id"] for n in nodes}
    # 扩展一跳
    edges = []
    for e in kg.get("edges") or []:
        if e.get("from") in ids or e.get("to") in ids:
            edges.append(e)
            ids.add(e.get("from"))
            ids.add(e.get("to"))
    all_nodes = [n for n in (kg.get("nodes") or []) if n.get("id") in ids]
    return {"ok": True, "topic": topic, "nodes": all_nodes, "edges": edges}


def impact_of(path_or_id: str) -> dict[str, Any]:
    ensure_graphs()
    dep = _read_json(CENTER / "architecture" / "dependency_graph.json", {})
    src = (path_or_id or "").strip()
    hit = [e for e in (dep.get("edges") or []) if e.get("from") == src or src in str(e.get("from"))]
    # BFS downstream
    seen = set()
    queue = [src]
    chain = []
    while queue:
        cur = queue.pop(0)
        if cur in seen:
            continue
        seen.add(cur)
        for e in dep.get("edges") or []:
            if e.get("from") == cur or (cur in str(e.get("from") or "")):
                dst = e.get("to")
                chain.append(e)
                if dst not in seen:
                    queue.append(dst)
    lessons = _read_json(CENTER / "memory" / "lessons.json", {}).get("lessons") or []
    related_lessons = [
        L
        for L in lessons
        if src.lower() in json.dumps(L, ensure_ascii=False).lower()
        or any(src.lower() in str(r).lower() for r in (L.get("refs") or []))
        or (L.get("topic") or "").lower() in src.lower()
        or src.lower() in (L.get("topic") or "").lower()
    ]
    return {
        "ok": True,
        "source": src,
        "direct": hit,
        "downstream": chain,
        "lessons": related_lessons,
    }


# ── Board snapshot (JSON) ───────────────────────────────────────────────

def sync_board_json(snap: dict[str, str] | None = None, counts: dict[str, int] | None = None) -> dict[str, Any]:
    ensure_runtime_dirs()
    snap = snap or {}
    counts = counts or {}
    risk = _read_json(RUNTIME / "risk.json", {})
    prev = _read_json(RUNTIME / "board.json", {})
    prev_m = (prev.get("metrics") if isinstance(prev, dict) else None) or {}

    def pick(key: str) -> str:
        v = snap.get(key)
        if v and v != "n/a":
            return str(v)
        pv = prev_m.get(key)
        return str(pv) if pv not in (None, "") else (str(v) if v is not None else "n/a")

    data = {
        "updated_at": _now(),
        "auto": True,
        "note": "BOARD.md 禁止手改；只跑 python scripts/ai_center.py board",
        "metrics": {
            "replace_ready": pick("replace_ready"),
            "menu_live_pct": pick("menu_live_pct"),
            "smoke": pick("smoke"),
            "tests": pick("tests"),
            "coverage": pick("coverage"),
            "commits": pick("commits"),
        },
        "tasks": counts or prev.get("tasks") or {},
        "high_risks_open": len(risk.get("open") or []),
    }
    _write_json(RUNTIME / "board.json", data)
    return data


# ── Context Engine ──────────────────────────────────────────────────────

def _recent_commits(n: int = 8) -> list[dict[str, str]]:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(ROOT), "log", f"-{n}", "--pretty=format:%h|%an|%s|%ci"],
            text=True,
            timeout=5,
        ).strip()
        rows = []
        for line in out.splitlines():
            parts = line.split("|", 3)
            if len(parts) == 4:
                rows.append({"hash": parts[0], "author": parts[1], "subject": parts[2], "at": parts[3]})
        return rows
    except Exception:  # noqa: BLE001
        return []


def _changed_files_today() -> list[str]:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(ROOT), "log", "--since=midnight", "--name-only", "--pretty=format:"],
            text=True,
            timeout=5,
        )
        files = sorted({ln.strip() for ln in out.splitlines() if ln.strip()})
        return files[:60]
    except Exception:  # noqa: BLE001
        return []


def build_context(*, agent: str = "") -> dict[str, Any]:
    """AI 启动第一调用：一次拿到组织大脑五件套摘要。"""
    ensure_runtime_dirs()
    sync_all(lightweight=True)
    tasks = _read_json(RUNTIME / "tasks.json", {})
    risk = _read_json(RUNTIME / "risk.json", {})
    mem = _read_json(RUNTIME / "memory.json", {})
    decisions = _read_json(RUNTIME / "decisions.json", {})
    board = _read_json(RUNTIME / "board.json", {})
    agents = _read_json(RUNTIME / "agents.json", {})
    changed = _changed_files_today()
    commits = _recent_commits()

    active_by_owner: dict[str, list[dict[str, Any]]] = {}
    for t in tasks.get("tasks") or []:
        if t.get("status") in {"claimed", "review", "testing", "open"}:
            active_by_owner.setdefault(t.get("owner") or "—", []).append(t)

    # 从今日改动猜主题
    themes: list[str] = []
    blob = " ".join(changed).lower()
    for key, label in [
        ("gjp_web", "UI/无感切换"),
        ("gjp_kpi", "概况KPI"),
        ("overview", "概况"),
        ("sales", "销售"),
        ("ai_center", "AI组织层"),
        ("ai_org", "AI Runtime"),
        ("erp_store", "ERP Store"),
        ("gjp_bill", "单据同步"),
    ]:
        if key in blob:
            themes.append(label)

    agent_profile = None
    if agent:
        for a in agents.get("agents") or []:
            if a.get("id") == agent or a.get("name") == agent or a.get("account") == agent:
                agent_profile = a
                break

    ctx = {
        "ok": True,
        "updated_at": _now(),
        "brain": "AI·ChatGPT · CAO / Architecture Brain",
        "boot_protocol": [
            "0. brain（Project Brain · Layer 5）← 第一步",
            "1. context",
            "2. architecture/SYSTEM_MAP.md + architecture_index.json + ownership.json",
            "3. knowledge/entities.json（UUID）+ graph.json",
            "4. decisions/DECISION_LOG.json",
            "5. risk → runtime/risk.json",
            "6. memory/lessons.json",
        ],
        "iron_law": [
            "属于哪个 Architecture？",
            "属于哪个 Knowledge（entity UUID）？",
            "影响哪些 Module？",
            "有没有 Decision？",
            "答不出 → 不能 Merge",
        ],
        "agent": agent_profile,
        "board": board.get("metrics") or {},
        "themes_today": themes,
        "changed_files_today": changed,
        "recent_commits": commits,
        "tasks_by_owner": active_by_owner,
        "review_waiting": [t for t in (tasks.get("tasks") or []) if t.get("status") == "review"],
        "high_risks": risk.get("open") or [],
        "decisions": decisions.get("decisions") or [],
        "lessons_top": (mem.get("lessons") or [])[:8],
        "memory_daily": (mem.get("daily_lines") or [])[:10],
        "commands": {
            "brain": "PYTHONPATH=. python scripts/ai_center.py brain",
            "refresh": "PYTHONPATH=. python scripts/ai_center.py sync",
            "board": "PYTHONPATH=. python scripts/ai_center.py board",
            "context": "PYTHONPATH=. python scripts/ai_center.py context",
            "entity": "PYTHONPATH=. python scripts/ai_center.py entity --id overview",
            "semantic": "PYTHONPATH=. python scripts/ai_center.py semantic-review",
            "impact_score": "PYTHONPATH=. python scripts/ai_center.py impact-score",
            "impact": "PYTHONPATH=. python scripts/ai_center.py impact --of zezong/gjp_kpi.py",
            "graph": "PYTHONPATH=. python scripts/ai_center.py graph --topic overview",
            "guard": "PYTHONPATH=. python scripts/ai_center.py guard",
            "timeline": "PYTHONPATH=. python scripts/ai_center.py timeline",
        },
    }
    # 附 brain 指针
    try:
        from .ai_native import build_brain

        brain = build_brain()
        ctx["project_brain"] = {
            "path": "ai-center/brain/brain.json",
            "entity_count": brain.get("knowledge", {}).get("entity_count"),
            "layers": brain.get("layers"),
        }
    except Exception:  # noqa: BLE001
        ctx["project_brain"] = {"path": "ai-center/brain/brain.json"}
    _write_json(RUNTIME / "context.json", ctx)
    return ctx


# ── Architecture Guard ──────────────────────────────────────────────────

ARCHITECTURE_RULES: list[dict[str, Any]] = [
    {
        "id": "AG-001",
        "name": "ai-center 禁业务码",
        "fail_if": lambda files, text: any(
            p.startswith("ai-center/") and p.endswith(".py") for p in files
        ),
        "msg": "禁止在 ai-center/ 放业务 Python；组织层只放 md/json，逻辑在 zezong/ 或 scripts/",
    },
    {
        "id": "AG-002",
        "name": "概况 KPI 必经 gjp_kpi",
        "fail_if": lambda files, text: (
            "zezong/erp_store.py" in files
            and re.search(r"def dashboard", text or "")
            and "overview_kpi" not in (text or "")
            and "gjp_kpi" not in (text or "")
        ),
        "msg": "改 dashboard 时必须仍调用 gjp_kpi.overview_kpi（L-001 / R-001）",
    },
    {
        "id": "AG-003",
        "name": "禁止伪停租文案",
        "fail_if": lambda files, text: bool(
            re.search(r"(已正式停租|对外宣布停租|replace_ready\s*=\s*100\s*(达成|已达成))", text or "")
        ),
        "msg": "禁止伪停租宣称；DEC-NO-FAKE-CUTOVER / REPLACE_READY_GATE",
    },
    {
        "id": "AG-004",
        "name": "手册 SSOT 不可平行总册",
        "fail_if": lambda files, text: any(
            re.search(r"技术手册.*终版|总手册\s*v2|逆向重构说明(?!·)", p) for p in files
        ),
        "msg": "禁止另起平行总手册（DEC-SSOT-HANDBOOK）",
    },
    {
        "id": "AG-005",
        "name": "改 KPI 必带 knowledge/risk 意识",
        "fail_if": lambda files, text: (
            "zezong/gjp_kpi.py" in files
            and "ai-center/memory/lessons.json" not in files
            and "ai-center/risk/" not in "".join(files)
        ),
        "msg": "改 gjp_kpi 时应同步 Review Object / 引用 L-001",
        "severity": "warn",
    },
    {
        "id": "AG-006",
        "name": "Ownership：同步层勿改 Overview KPI",
        "fail_if": lambda files, text: (
            "zezong/gjp_bill_sync.py" in files
            and bool(re.search(r"overview_kpi|利润|毛利", text or ""))
            and "gjp_kpi" not in "".join(files)
        ),
        "msg": "gjp_bill_sync 归属 GJPSync，不属于 Overview；KPI 去 gjp_kpi.py",
    },
    {
        "id": "AG-007",
        "name": "Brain/Native 层勿塞业务单据逻辑",
        "fail_if": lambda files, text: (
            ("zezong/ai_native.py" in files or "zezong/ai_org_runtime.py" in files)
            and bool(re.search(r"def create_document|INSERT INTO documents", text or ""))
        ),
        "msg": "Intelligence/Organization 层禁止塞进销存写库逻辑",
    },
]


def _git_diff_names(base: str = "HEAD") -> list[str]:
    try:
        # unstaged + staged + last commit if clean working tree hint
        out = subprocess.check_output(
            ["git", "-C", str(ROOT), "diff", "--name-only", base],
            text=True,
            timeout=8,
        )
        names = [ln.strip() for ln in out.splitlines() if ln.strip()]
        if not names:
            out2 = subprocess.check_output(
                ["git", "-C", str(ROOT), "diff", "--name-only", "--cached"],
                text=True,
                timeout=5,
            )
            names = [ln.strip() for ln in out2.splitlines() if ln.strip()]
        return names
    except Exception:  # noqa: BLE001
        return []


def architecture_guard(*, files: list[str] | None = None) -> dict[str, Any]:
    files = files or _git_diff_names()
    # 读相关文件文本（限量）
    blobs: list[str] = []
    for rel in files[:40]:
        p = ROOT / rel
        if p.is_file() and p.suffix in {".py", ".md", ".html", ".js", ".json"}:
            try:
                blobs.append(p.read_text(encoding="utf-8", errors="replace")[:80000])
            except Exception:  # noqa: BLE001
                pass
    text = "\n".join(blobs)
    fails: list[dict[str, str]] = []
    warns: list[dict[str, str]] = []
    for rule in ARCHITECTURE_RULES:
        try:
            hit = bool(rule["fail_if"](files, text))
        except Exception:  # noqa: BLE001
            hit = False
        if not hit:
            continue
        row = {"id": rule["id"], "name": rule["name"], "msg": rule["msg"]}
        if rule.get("severity") == "warn":
            warns.append(row)
        else:
            fails.append(row)

    # 铁律四问（仅对有代码变更时强制）
    semantic = None
    try:
        from .ai_native import change_impact_score

        score = change_impact_score(files)
        code_files = [f for f in files if f.startswith("zezong/") or f.startswith("scripts/")]
        if code_files and not score.get("can_merge"):
            fails.append(
                {
                    "id": "AG-IRON",
                    "name": "四问铁律",
                    "msg": score.get("merge_block_reason")
                    or "答不出 Architecture/Knowledge/Module/Decision → 不能 Merge",
                }
            )
        elif files and not score.get("can_merge") and score.get("merge_block_reason") != "无变更文件":
            warns.append(
                {
                    "id": "AG-IRON",
                    "name": "四问铁律（文档变更）",
                    "msg": score.get("merge_block_reason") or "建议补全 entity 映射",
                }
            )
        semantic = {
            "boss_one_liner": score.get("boss_one_liner"),
            "risk": score.get("risk"),
            "modules_count": (score.get("impact") or {}).get("modules_count"),
            "entities": score.get("entities"),
            "can_merge": score.get("can_merge"),
        }
    except Exception:  # noqa: BLE001
        pass

    # 产品宪法（TASK-0005）
    try:
        from .productization import constitution_guard

        for row in constitution_guard(files, text):
            fails.append(row)
    except Exception:  # noqa: BLE001
        pass

    # Customer Zero ROI（TASK-0006 · CPO）
    try:
        from .customer_zero import require_roi_for_files, swimlane_guard

        for row in require_roi_for_files(files):
            fails.append(row)
        for row in swimlane_guard(files, text):
            warns.append(row)
    except Exception:  # noqa: BLE001
        pass

    # Group Legal Entity（TASK-0007）
    try:
        from .group_business import constitution_group_guard

        for row in constitution_group_guard(files, text):
            fails.append(row)
    except Exception:  # noqa: BLE001
        pass

    # Project Rule-001 already via swimlane_guard warns

    decisions = _read_json(RUNTIME / "decisions.json", {}).get("decisions") or []
    verdict = "fail" if fails else "pass"
    result = {
        "ok": verdict == "pass",
        "verdict": verdict,
        "updated_at": _now(),
        "files": files,
        "fails": fails,
        "warns": warns,
        "semantic": semantic,
        "decisions_count": len(decisions),
        "review": {
            "task": "GUARD",
            "files": files,
            "risk": [f["id"] for f in fails],
            "impact": [w["id"] for w in warns],
            "need_tests": ["cutover_smoke"] if any("erp_store" in f or "gjp_kpi" in f for f in files) else [],
            "verdict": "block" if fails else "pass",
            "reviewer": "architecture-guard",
        },
    }
    _write_json(RUNTIME / "guard_latest.json", result)
    return result


def sync_all(*, lightweight: bool = False, snap: dict[str, str] | None = None, counts: dict[str, int] | None = None) -> dict[str, Any]:
    ensure_runtime_dirs()
    out = {
        "agents": sync_agents(),
        "tasks": sync_tasks(),
        "reviews": sync_reviews(),
        "memory": sync_memory(),
        "risk": sync_risk(),
        "decisions": sync_decisions(),
        "board": sync_board_json(snap, counts or (sync_tasks().get("counts"))),
    }
    if not lightweight:
        out["graphs"] = ensure_graphs()
        try:
            from .ai_native import sync_native

            out["native"] = sync_native()
        except Exception as e:  # noqa: BLE001
            out["native_error"] = str(e)
        try:
            from .productization import build_product_snapshot

            out["product"] = build_product_snapshot()
        except Exception as e:  # noqa: BLE001
            out["product_error"] = str(e)
        try:
            from .customer_zero import build_metrics, build_replace_snapshot

            out["customer_zero"] = build_metrics()
            out["replace"] = build_replace_snapshot()
        except Exception as e:  # noqa: BLE001
            out["customer_zero_error"] = str(e)
        try:
            from .ai_wartime import build_wartime_snapshot, ensure_daily_stubs

            ensure_daily_stubs()
            out["wartime"] = build_wartime_snapshot()
        except Exception as e:  # noqa: BLE001
            out["wartime_error"] = str(e)
        try:
            from .ai_factory import build_factory_snapshot

            out["ai_factory"] = build_factory_snapshot()
        except Exception as e:  # noqa: BLE001
            out["ai_factory_error"] = str(e)
        try:
            from .group_business import build_group_snapshot

            out["group_business"] = build_group_snapshot()
        except Exception as e:  # noqa: BLE001
            out["group_business_error"] = str(e)
    return {"ok": True, "updated_at": _now(), "keys": list(out.keys())}
