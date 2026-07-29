"""AI Native Engineering · Project Brain + AI Employees（TASK-CHATGPT-0003/0004）

Layer 5 Intelligence：机器可理解的工程知识（Project Brain）。
Layer 6 AI Employees：可上岗的 AI 岗位编制（愿景见 docs/VISION.md）。

所有 AI 启动第一步读 brain.json（不是 README）。
战略定位：AI Native Business OS —— 不是卖 ERP，是卖 AI 员工。
"""
from __future__ import annotations

import json
import re
import subprocess
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CENTER = ROOT / "ai-center"
RUNTIME = CENTER / "runtime"
NS = uuid.UUID("a1b2c3d4-e5f6-7890-abcd-ef1234567890")  # ZZERP entity namespace


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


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


def entity_uuid(slug: str) -> str:
    """稳定 UUID：同一 slug 永远同一 ID（跨机器可复现）。"""
    return str(uuid.uuid5(NS, f"zzerp:entity:{slug}"))


# ── Seed catalog ────────────────────────────────────────────────────────

# slug → human label + layer + ownership hints
ENTITY_SEED: dict[str, dict[str, Any]] = {
    "overview": {
        "label": "概况",
        "layer": "Business",
        "architecture": ["ERP", "Inventory", "Overview"],
        "owner_module": "zezong/gjp_kpi.py",
        "owner_fn": "overview_kpi",
        "not_owner": ["sales_analysis"],
        "api": ["GET /api/erp/overview"],
        "ui": ["zezong/static/gjp_web.html#panelOverview"],
        "tests": ["tests related to overview KPI / cutover_smoke"],
        "knowledge_md": ["knowledge/UI_PARITY.md", "docs/gjp-learning/OVERVIEW_KPI_SSOT.md"],
        "decisions": ["DEC-GJP-COPY", "DEC-SSOT-HANDBOOK"],
        "risks": ["R-001"],
        "lessons": ["L-001"],
    },
    "sales_analysis": {
        "label": "销售分析",
        "layer": "Business",
        "architecture": ["ERP", "Sales", "SalesAnalysis"],
        "owner_module": "zezong/gjp_kpi.py",
        "owner_fn": "sales_pure_kpi",
        "not_owner": [],
        "api": ["GET /api/erp/analysis?kind=sales"],
        "ui": ["zezong/static/gjp_web.html#sales_analysis"],
        "tests": ["analysis sales dims"],
        "knowledge_md": ["knowledge/sales.md"],
        "decisions": ["DEC-GJP-COPY"],
        "risks": ["R-001"],
        "lessons": ["L-001"],
    },
    "inventory": {
        "label": "库存",
        "layer": "Business",
        "architecture": ["ERP", "Inventory"],
        "owner_module": "zezong/erp_store.py",
        "owner_fn": None,
        "not_owner": [],
        "api": ["GET /api/erp/inventory", "GET /api/erp/stock/*"],
        "ui": ["zezong/static/gjp_web.html#panelStock"],
        "tests": ["stock / low-stock"],
        "knowledge_md": ["knowledge/inventory.md"],
        "decisions": ["DEC-SSOT-HANDBOOK"],
        "risks": [],
        "lessons": [],
    },
    "purchase": {
        "label": "进货",
        "layer": "Business",
        "architecture": ["ERP", "Purchase"],
        "owner_module": "zezong/erp_store.py",
        "api": ["POST /api/erp/docs (po/inbound)", "GET /api/erp/docs"],
        "ui": ["docs list / docNew"],
        "tests": ["purchase docs"],
        "knowledge_md": ["knowledge/purchase.md"],
        "decisions": ["DEC-GJP-COPY"],
        "risks": [],
        "lessons": [],
    },
    "sales": {
        "label": "销售开单",
        "layer": "Business",
        "architecture": ["ERP", "Sales"],
        "owner_module": "zezong/erp_store.py",
        "api": ["POST /api/erp/docs (so/outbound)"],
        "ui": ["docs list / docNew"],
        "tests": ["sales docs"],
        "knowledge_md": ["knowledge/sales.md"],
        "decisions": ["DEC-GJP-COPY"],
        "risks": [],
        "lessons": [],
    },
    "permission": {
        "label": "权限 / AI 账号",
        "layer": "Platform",
        "architecture": ["Platform", "RBAC"],
        "owner_module": "zezong/erp_rbac.py",
        "api": ["GET /api/me", "GET /api/erp/rbac"],
        "ui": ["login / operators"],
        "tests": ["rbac"],
        "knowledge_md": ["knowledge/permission.md"],
        "decisions": ["DEC-0001"],
        "risks": ["R-005"],
        "lessons": ["L-004"],
    },
    "api": {
        "label": "Open API",
        "layer": "Platform",
        "architecture": ["Platform", "API"],
        "owner_module": "zezong/erp_api.py",
        "api": ["/api/erp/*"],
        "ui": [],
        "tests": ["erp_api routes"],
        "knowledge_md": ["knowledge/api.md", "docs/OPEN_API.md"],
        "decisions": ["DEC-SSOT-HANDBOOK"],
        "risks": [],
        "lessons": [],
    },
    "ui_parity": {
        "label": "管家婆无感切换",
        "layer": "Presentation",
        "architecture": ["Presentation", "UI"],
        "owner_module": "zezong/static/gjp_web.html",
        "api": [],
        "ui": ["zezong/static/gjp_web.html", "zezong/static/gjp_web.css"],
        "tests": ["UI parity smoke"],
        "knowledge_md": ["knowledge/UI_PARITY.md"],
        "decisions": ["DEC-GJP-COPY"],
        "risks": [],
        "lessons": [],
    },
    "cutover": {
        "label": "停租",
        "layer": "Business",
        "architecture": ["ERP", "Cutover"],
        "owner_module": "docs/REPLACE_READY_GATE.md",
        "api": [],
        "ui": [],
        "tests": ["cutover_smoke", "capability_audit"],
        "knowledge_md": ["knowledge/cutover.md", "docs/REPLACE_READY_GATE.md"],
        "decisions": ["DEC-NO-FAKE-CUTOVER"],
        "risks": ["R-002"],
        "lessons": ["L-003"],
    },
    "gjp_sync": {
        "label": "管家婆同步/吸收",
        "layer": "Platform",
        "architecture": ["Platform", "GJPSync"],
        "owner_module": "zezong/gjp_bill_sync.py",
        "api": ["POST /api/erp/absorb", "POST /api/erp/gjp/*"],
        "ui": ["btnAbsorb"],
        "tests": ["absorb / live_sync"],
        "knowledge_md": ["knowledge/api.md"],
        "decisions": ["DEC-GJP-COPY"],
        "risks": ["R-006", "R-008"],
        "lessons": ["L-002"],
    },
    "ai_org": {
        "label": "AI Organization / Runtime",
        "layer": "Organization",
        "architecture": ["Organization", "AICenter"],
        "owner_module": "zezong/ai_org_runtime.py",
        "api": ["/api/erp/ai-center/*"],
        "ui": ["/ai", "panelAiCenter"],
        "tests": ["ai_center CLI"],
        "knowledge_md": ["ai-center/README.md"],
        "decisions": ["DEC-0001", "DEC-0002", "DEC-0003"],
        "risks": ["R-003"],
        "lessons": ["L-005"],
    },
    "project_brain": {
        "label": "Project Brain（Layer 5 Intelligence）",
        "layer": "Intelligence",
        "architecture": ["Intelligence", "Brain"],
        "owner_module": "zezong/ai_native.py",
        "api": ["/api/erp/ai-center/brain", "/api/erp/ai-center/semantic-review"],
        "ui": ["/ai Brain"],
        "tests": ["ai_center.py brain|semantic-review|impact-score"],
        "knowledge_md": ["ai-center/architecture/LAYERS.md", "docs/VISION.md"],
        "decisions": ["DEC-0003", "DEC-0004"],
        "risks": [],
        "lessons": [],
    },
    "ai_employees": {
        "label": "AI Employees（Layer 6）",
        "layer": "AIEmployees",
        "architecture": ["AIEmployees", "Roles"],
        "owner_module": "docs/VISION.md",
        "api": [],
        "ui": ["未来：AI 岗位登录编制"],
        "tests": [],
        "knowledge_md": ["docs/VISION.md", "knowledge/permission.md"],
        "decisions": ["DEC-0004"],
        "risks": [],
        "lessons": [],
        "roles_target": [
            "AI采购",
            "AI销售",
            "AI客服",
            "AI运营",
            "AI财务",
            "AI仓库",
            "AI老板秘书",
        ],
    },
    "dashboard_fn": {
        "label": "erp_store.dashboard",
        "layer": "Platform",
        "architecture": ["ERP", "Inventory", "Overview"],
        "owner_module": "zezong/erp_store.py",
        "owner_fn": "dashboard",
        "belongs_entity": "overview",
        "api": ["GET /api/erp/overview"],
        "ui": ["panelOverview"],
        "tests": [],
        "knowledge_md": ["docs/gjp-learning/OVERVIEW_KPI_SSOT.md"],
        "decisions": [],
        "risks": ["R-001"],
        "lessons": ["L-001"],
    },
}

# file path → entity slug (Ownership SSOT)
FILE_OWNERSHIP: dict[str, dict[str, Any]] = {
    "zezong/gjp_kpi.py": {
        "primary_entity": "overview",
        "also": ["sales_analysis"],
        "not": [],
        "note": "overview_kpi→Overview；sales_pure_kpi→SalesAnalysis；禁止混口径",
    },
    "zezong/erp_store.py": {
        "primary_entity": "inventory",
        "also": ["overview", "sales", "purchase", "dashboard_fn"],
        "not": [],
        "note": "dashboard 必须调用 gjp_kpi.overview_kpi",
    },
    "zezong/erp_api.py": {
        "primary_entity": "api",
        "also": ["overview", "sales_analysis", "inventory"],
        "not": [],
    },
    "zezong/gjp_bill_sync.py": {
        "primary_entity": "gjp_sync",
        "also": ["inventory"],
        "not": ["overview"],
        "note": "同步写库；KPI 口径不在此文件改",
    },
    "zezong/static/gjp_web.html": {
        "primary_entity": "ui_parity",
        "also": ["overview", "sales_analysis", "ai_org"],
        "not": [],
    },
    "zezong/static/gjp_web.css": {
        "primary_entity": "ui_parity",
        "also": [],
        "not": [],
    },
    "zezong/ai_org_runtime.py": {
        "primary_entity": "ai_org",
        "also": ["project_brain"],
        "not": ["overview", "sales"],
    },
    "zezong/ai_native.py": {
        "primary_entity": "project_brain",
        "also": ["ai_org"],
        "not": ["overview", "sales", "inventory"],
    },
    "zezong/ai_center_api.py": {
        "primary_entity": "ai_org",
        "also": ["project_brain", "api"],
        "not": [],
    },
    "scripts/ai_center.py": {
        "primary_entity": "ai_org",
        "also": ["project_brain"],
        "not": [],
    },
    "zezong/erp_rbac.py": {
        "primary_entity": "permission",
        "also": [],
        "not": [],
    },
    "docs/REPLACE_READY_GATE.md": {
        "primary_entity": "cutover",
        "also": [],
        "not": [],
    },
}


def ensure_native_dirs() -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (CENTER / "knowledge").mkdir(parents=True, exist_ok=True)
    (CENTER / "architecture").mkdir(parents=True, exist_ok=True)
    (CENTER / "timeline").mkdir(parents=True, exist_ok=True)
    (CENTER / "brain").mkdir(parents=True, exist_ok=True)


def build_entities() -> dict[str, Any]:
    ensure_native_dirs()
    entities: dict[str, Any] = {}
    by_uuid: dict[str, str] = {}
    for slug, meta in ENTITY_SEED.items():
        eid = entity_uuid(slug)
        by_uuid[eid] = slug
        row = {
            "uuid": eid,
            "slug": slug,
            "label": meta.get("label") or slug,
            "layer": meta.get("layer") or "Business",
            "architecture": meta.get("architecture") or [],
            "owner": meta.get("owner_module"),
            "owner_fn": meta.get("owner_fn"),
            "not_owner": meta.get("not_owner") or [],
            "belongs_entity": meta.get("belongs_entity"),
            "api": meta.get("api") or [],
            "ui": meta.get("ui") or [],
            "tests": meta.get("tests") or [],
            "knowledge_md": meta.get("knowledge_md") or [],
            "decisions": meta.get("decisions") or [],
            "risks": meta.get("risks") or [],
            "lessons": meta.get("lessons") or [],
        }
        entities[slug] = row
    data = {
        "updated_at": _now(),
        "schema": "ai-native-entities-v1",
        "rule": "AI 引用用 uuid；slug 仅作人类别名",
        "entities": entities,
        "by_uuid": by_uuid,
    }
    path = CENTER / "knowledge" / "entities.json"
    # 保留已有自定义字段（人工追加的 api/tests）
    prev = _read_json(path, {})
    if isinstance(prev, dict) and isinstance(prev.get("entities"), dict):
        for slug, old in prev["entities"].items():
            if slug in entities and isinstance(old, dict):
                for k in ("api", "ui", "tests", "knowledge_md"):
                    if old.get(k) and not entities[slug].get(k):
                        entities[slug][k] = old[k]
    _write_json(path, data)
    _write_json(RUNTIME / "entities.json", data)
    return data


def build_ownership() -> dict[str, Any]:
    ensure_native_dirs()
    ents = build_entities()["entities"]
    files: dict[str, Any] = {}
    for path, meta in FILE_OWNERSHIP.items():
        primary = meta["primary_entity"]
        pe = ents.get(primary) or {}
        files[path] = {
            "path": path,
            "primary_entity": primary,
            "primary_uuid": pe.get("uuid") or entity_uuid(primary),
            "also_entities": meta.get("also") or [],
            "also_uuids": [entity_uuid(s) for s in (meta.get("also") or [])],
            "not_entities": meta.get("not") or [],
            "note": meta.get("note") or "",
        }
    data = {
        "updated_at": _now(),
        "schema": "ai-native-ownership-v1",
        "rule": "乱改归属 → Architecture Guard / Semantic Review Fail",
        "files": files,
    }
    _write_json(CENTER / "architecture" / "ownership.json", data)
    _write_json(RUNTIME / "ownership.json", data)
    return data


def build_architecture_index() -> dict[str, Any]:
    """File → belongs_to → Layer → Domain → Entity → AI."""
    ensure_native_dirs()
    ents = build_entities()["entities"]
    own = build_ownership()["files"]
    index: list[dict[str, Any]] = []
    for path, meta in own.items():
        slug = meta["primary_entity"]
        e = ents.get(slug) or {}
        arch = e.get("architecture") or ["ERP"]
        index.append(
            {
                "file": path,
                "belongs_to": {
                    "layer": e.get("layer") or "Business",
                    "domain": arch[1] if len(arch) > 1 else (arch[0] if arch else "ERP"),
                    "entity_slug": slug,
                    "entity_uuid": meta.get("primary_uuid"),
                    "entity_label": e.get("label"),
                    "architecture_path": arch,
                },
                "intelligence": "ProjectBrain",
            }
        )
    # 六层声明（愿景 docs/VISION.md · DEC-0004）
    layers = [
        {"id": 1, "name": "Business", "aka": "ERP", "owner": "Cursor+Codex"},
        {"id": 2, "name": "Platform", "aka": "API", "owner": "Cursor"},
        {"id": 3, "name": "Presentation", "aka": "UI", "owner": "Cursor"},
        {"id": 4, "name": "Organization", "aka": "AI Center", "owner": "ChatGPT+Cursor"},
        {"id": 5, "name": "Intelligence", "aka": "Project Brain", "owner": "ChatGPT(define)+Cursor(impl)+Codex(verify)"},
        {"id": 6, "name": "AIEmployees", "aka": "AI Employees", "owner": "ChatGPT(define)+Cursor(impl)+Codex(verify)"},
    ]
    data = {
        "updated_at": _now(),
        "schema": "ai-native-arch-index-v2",
        "vision": "docs/VISION.md",
        "positioning": "AI Native Business OS（不是卖 ERP，是卖 AI 员工）",
        "layers": layers,
        "index": index,
    }
    _write_json(CENTER / "architecture" / "architecture_index.json", data)
    _write_json(RUNTIME / "architecture_index.json", data)
    # 人读
    lines = [
        "# Architecture Index · 六层",
        "",
        "> 愿景：`docs/VISION.md` · **AI Native Business OS**",
        "",
        "| Layer | Name | Aka | Owner |",
        "|------:|------|-----|-------|",
    ]
    for L in layers:
        lines.append(f"| {L['id']} | {L['name']} | {L['aka']} | {L['owner']} |")
    lines += [
        "",
        "Layer 5 让 AI **懂工程**；Layer 6 让 AI **顶岗位**。",
        "",
        "## File → Entity",
        "",
        "| File | Layer | Domain | Entity | UUID |",
        "|------|-------|--------|--------|------|",
    ]
    for row in index:
        b = row["belongs_to"]
        lines.append(
            f"| `{row['file']}` | {b['layer']} | {b['domain']} | {b['entity_slug']} | `{b['entity_uuid'][:8]}…` |"
        )
    (CENTER / "architecture" / "LAYERS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return data


def append_timeline(event: dict[str, Any]) -> Path:
    ensure_native_dirs()
    day = datetime.now().strftime("%Y-%m-%d")
    path = CENTER / "timeline" / f"{day}.jsonl"
    row = {
        "at": event.get("at") or _ts(),
        "agent": event.get("agent") or "system",
        "action": event.get("action") or "note",
        "entity": event.get("entity"),
        "entity_uuid": event.get("entity_uuid"),
        "files": event.get("files") or [],
        "task": event.get("task"),
        "detail": event.get("detail") or "",
        "impact_score": event.get("impact_score"),
        "risk": event.get("risk"),
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    # runtime 镜像最近 100 条
    recent = load_timeline(limit=100)
    _write_json(RUNTIME / "timeline.json", {"updated_at": _now(), "events": recent})
    return path


def load_timeline(limit: int = 50) -> list[dict[str, Any]]:
    ensure_native_dirs()
    events: list[dict[str, Any]] = []
    files = sorted((CENTER / "timeline").glob("*.jsonl"), reverse=True)
    for p in files:
        for line in reversed(p.read_text(encoding="utf-8").splitlines()):
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except Exception:  # noqa: BLE001
                continue
            if len(events) >= limit:
                return list(reversed(events))
    return list(reversed(events))


def _git_diff_names() -> list[str]:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(ROOT), "diff", "--name-only", "HEAD"],
            text=True,
            timeout=8,
        )
        names = [ln.strip().strip('"') for ln in out.splitlines() if ln.strip()]
        if not names:
            out2 = subprocess.check_output(
                ["git", "-C", str(ROOT), "diff", "--name-only", "--cached"],
                text=True,
                timeout=5,
            )
            names = [ln.strip().strip('"') for ln in out2.splitlines() if ln.strip()]
        # 解码 git 八进制路径
        cleaned = []
        for n in names:
            if "\\" in n:
                try:
                    cleaned.append(n.encode("utf-8").decode("unicode_escape"))
                except Exception:  # noqa: BLE001
                    cleaned.append(n)
            else:
                cleaned.append(n)
        return cleaned
    except Exception:  # noqa: BLE001
        return []


def resolve_file_entities(path: str) -> list[str]:
    own = _read_json(CENTER / "architecture" / "ownership.json", {})
    files = own.get("files") or {}
    if path in files:
        meta = files[path]
        return [meta["primary_entity"]] + list(meta.get("also_entities") or [])
    # 前缀模糊
    for k, meta in files.items():
        if path.endswith(k) or k.endswith(path) or path in k:
            return [meta["primary_entity"]] + list(meta.get("also_entities") or [])
    # 启发式
    p = path.lower()
    if "gjp_kpi" in p:
        return ["overview", "sales_analysis"]
    if "overview" in p:
        return ["overview"]
    if "gjp_bill" in p or "absorb" in p:
        return ["gjp_sync"]
    if "gjp_web" in p:
        return ["ui_parity"]
    if "ai_native" in p or "brain" in p:
        return ["project_brain"]
    if "ai_org" in p or "ai_center" in p or path.startswith("ai-center/"):
        return ["ai_org"]
    if "erp_store" in p:
        return ["inventory", "overview"]
    if "erp_api" in p:
        return ["api"]
    return []


def change_impact_score(files: list[str] | None = None) -> dict[str, Any]:
    """CHANGE IMPACT SCORE：模块数 + 风险等级 + 建议。"""
    ensure_native_dirs()
    files = files or _git_diff_names()
    ents = build_entities()["entities"]
    hit_slugs: set[str] = set()
    modules: set[str] = set()
    apis: set[str] = set()
    uis: set[str] = set()
    tests: set[str] = set()
    decisions: set[str] = set()
    risks: set[str] = set()
    lessons: set[str] = set()

    for f in files:
        modules.add(f)
        for slug in resolve_file_entities(f):
            hit_slugs.add(slug)
            e = ents.get(slug) or {}
            for a in e.get("api") or []:
                apis.add(a)
            for u in e.get("ui") or []:
                uis.add(u)
            for t in e.get("tests") or []:
                tests.add(t)
            for d in e.get("decisions") or []:
                decisions.add(d)
            for r in e.get("risks") or []:
                risks.add(r)
            for L in e.get("lessons") or []:
                lessons.add(L)
            # 下游：architecture path 节点也计模块
            for a in e.get("architecture") or []:
                modules.add(f"arch:{a}")

    # 依赖图下游
    try:
        from .ai_org_runtime import impact_of

        for f in files:
            if f.startswith("zezong/") or f.startswith("scripts/"):
                imp = impact_of(f)
                for e in imp.get("downstream") or []:
                    modules.add(str(e.get("to")))
                    hit_slugs.update(resolve_file_entities(str(e.get("to"))))
    except Exception:  # noqa: BLE001
        pass

    n_mod = len(modules)
    # 风险等级
    if any(s in hit_slugs for s in ("overview", "cutover", "gjp_sync")) or n_mod >= 12:
        risk = "High"
    elif n_mod >= 5 or "sales_analysis" in hit_slugs:
        risk = "Medium"
    elif n_mod == 0:
        risk = "Unknown"
    else:
        risk = "Low"

    suggest: list[str] = []
    if risk == "High":
        suggest.append("增加 Regression（cutover_smoke + 相关 KPI 对拍）")
        suggest.append("ChatGPT Semantic Review 必过")
    if "overview" in hit_slugs:
        suggest.append("禁止直接改 dashboard 算法；走 gjp_kpi.overview_kpi（L-001）")
    if "cutover" in hit_slugs:
        suggest.append("禁止对外宣称停租（DEC-NO-FAKE-CUTOVER）")
    if not suggest and n_mod:
        suggest.append("Codex 跑相关单测 / smoke")

    # 四问
    four = {
        "architecture": sorted({a for s in hit_slugs for a in (ents.get(s) or {}).get("architecture") or []}),
        "knowledge_entities": [
            {"slug": s, "uuid": (ents.get(s) or {}).get("uuid"), "label": (ents.get(s) or {}).get("label")}
            for s in sorted(hit_slugs)
        ],
        "modules": sorted(modules)[:40],
        "decisions": sorted(decisions),
    }
    can_merge = bool(four["architecture"] and four["knowledge_entities"]) and risk != "Unknown"
    if hit_slugs and not four["decisions"] and risk == "High":
        can_merge = False  # 高风险无 Decision → 不能 Merge

    score = {
        "updated_at": _now(),
        "files": files,
        "impact": {
            "modules_count": n_mod,
            "entities_count": len(hit_slugs),
            "apis_count": len(apis),
            "uis_count": len(uis),
        },
        "risk": risk,
        "suggest": suggest,
        "entities": four["knowledge_entities"],
        "apis": sorted(apis),
        "uis": sorted(uis),
        "tests": sorted(tests),
        "risks": sorted(risks),
        "lessons": sorted(lessons),
        "four_questions": four,
        "can_merge": can_merge,
        "merge_block_reason": None
        if can_merge
        else (
            "无法回答四问（Architecture/Knowledge/Module/Decision）或高风险无 Decision"
            if files
            else "无变更文件"
        ),
        "boss_one_liner": (
            f"本次影响 {n_mod} 个模块节点 · 风险 {risk}"
            + (
                " · 建议勿急 Merge"
                if (not can_merge or risk == "High")
                else " · 可审后合"
            )
            if not can_merge
            else (
                f"本次影响 {n_mod} 个模块节点 · 风险 {risk}"
                + (" · 高风险：须 Semantic Review + Regression 后再合" if risk == "High" else " · 可审后合")
            )
        ),
    }
    _write_json(RUNTIME / "impact_score_latest.json", score)
    return score


def semantic_review(files: list[str] | None = None, *, agent: str = "cursor") -> dict[str, Any]:
    """Semantic Review：不是看 Diff，而是自动报告影响面。"""
    ensure_native_dirs()
    files = files or _git_diff_names()
    score = change_impact_score(files)
    ents = build_entities()["entities"]

    # Ownership 违规：改了 not_entities 归属的文件意图
    ownership_fails: list[str] = []
    own_files = (_read_json(CENTER / "architecture" / "ownership.json", {}) or {}).get("files") or {}
    for f in files:
        meta = own_files.get(f)
        if not meta:
            continue
        # 若文件声明 not 某个 entity，但同 diff 又改了该 entity 的 owner_module 且意图混乱——简化：gjp_bill_sync 改 KPI 文案
        if f == "zezong/gjp_bill_sync.py":
            ownership_fails.append("gjp_bill_sync 不属于 Overview KPI；勿在此改利润口径")
        if f == "zezong/ai_native.py" and any(x in files for x in ("zezong/gjp_kpi.py",)):
            pass

    # dashboard 启发式
    semantic_hits: list[str] = []
    for f in files:
        if f.endswith("erp_store.py") or "dashboard" in f:
            semantic_hits.extend(
                [
                    "影响 Entity: overview（概况）",
                    "影响：利润/成本/费用口径（若动 KPI 路径）",
                    "影响：销售分析（dashboard 被 analysis 复用部分字段）",
                    "影响：API GET /api/erp/overview",
                    "影响：测试 cutover / KPI 对拍",
                ]
            )
        if "gjp_kpi" in f:
            semantic_hits.extend(
                [
                    "影响 Entity: overview + sales_analysis",
                    "影响：利润（overview_kpi）",
                    "影响：销售分析（sales_pure_kpi）",
                    "影响：API overview + analysis",
                    "必跑：Regression + L-001 对照",
                ]
            )

    semantic_hits = list(dict.fromkeys(semantic_hits))  # unique keep order

    verdict = "pass"
    if not score.get("can_merge"):
        verdict = "fail"
    if score.get("risk") == "High" and not score.get("four_questions", {}).get("decisions"):
        verdict = "fail"
    if ownership_fails:
        verdict = "fail"

    review = {
        "ok": verdict == "pass",
        "verdict": verdict,
        "type": "semantic",
        "updated_at": _now(),
        "agent": agent,
        "files": files,
        "impact_score": score,
        "semantic": semantic_hits
        or [f"触及实体：{', '.join(e['slug'] for e in score.get('entities') or []) or '（未映射）'}"],
        "ownership_fails": ownership_fails,
        "entities": score.get("entities"),
        "boss_one_liner": score.get("boss_one_liner"),
        "four_questions": score.get("four_questions"),
        "need_tests": score.get("tests") or [],
        "suggest": score.get("suggest") or [],
    }
    _write_json(RUNTIME / "semantic_review_latest.json", review)
    # 写 Review Object
    obj = {
        "task": "SEMANTIC",
        "type": "semantic",
        "files": files,
        "risk": score.get("risks") or [],
        "impact": [e.get("slug") for e in (score.get("entities") or [])],
        "need_tests": list(score.get("tests") or []),
        "impact_score": {
            "modules_count": score.get("impact", {}).get("modules_count"),
            "risk": score.get("risk"),
            "can_merge": score.get("can_merge"),
        },
        "verdict": "block" if verdict == "fail" else "pass",
        "reviewer": "semantic-engine",
        "note": score.get("boss_one_liner"),
        "updated_at": _now(),
    }
    _write_json(CENTER / "reviews" / "objects" / "SEMANTIC_LATEST.json", obj)

    append_timeline(
        {
            "agent": agent,
            "action": "semantic_review",
            "files": files,
            "detail": score.get("boss_one_liner"),
            "impact_score": score.get("impact", {}).get("modules_count"),
            "risk": score.get("risk"),
            "entity": (score.get("entities") or [{}])[0].get("slug") if score.get("entities") else None,
            "entity_uuid": (score.get("entities") or [{}])[0].get("uuid") if score.get("entities") else None,
        }
    )
    return review


def build_brain() -> dict[str, Any]:
    """Project Brain · 所有 AI 启动唯一入口。"""
    ensure_native_dirs()
    ents = build_entities()
    arch = build_architecture_index()
    own = build_ownership()
    timeline = load_timeline(40)
    decisions = _read_json(RUNTIME / "decisions.json", _read_json(CENTER / "decisions" / "DECISION_LOG.json", {}))
    risk = _read_json(RUNTIME / "risk.json", {})
    memory = _read_json(RUNTIME / "memory.json", {})
    board = _read_json(RUNTIME / "board.json", {})
    context = _read_json(RUNTIME / "context.json", {})
    dep = _read_json(CENTER / "architecture" / "dependency_graph.json", {})
    impact = _read_json(RUNTIME / "impact_score_latest.json", {})
    semantic = _read_json(RUNTIME / "semantic_review_latest.json", {})

    brain = {
        "ok": True,
        "schema": "zzerp-project-brain-v2",
        "updated_at": _now(),
        "title": "ZZERP Project Brain",
        "vision": "docs/VISION.md",
        "positioning": "AI Native Business OS",
        "slogan": "今天给泽众做 ERP；五年后卖 AI 员工与 AI 原生企业操作系统",
        "product_slogan": "泽众是第一位客户，而不是唯一客户。",
        "phase": "Customer Zero",
        "positioning": "Measurable AI Native ERP",
        "cpo": "AI·ChatGPT · CPO + CAO",
        "layer": 5,
        "layer_name": "Intelligence",
        "top_layer": 6,
        "top_layer_name": "AIEmployees",
        "defined_by": "AI·ChatGPT · CPO + CAO",
        "implemented_by": "Cursor",
        "verified_by": "Codex",
        "boot": {
            "rule": "所有 AI 启动第一步读本对象（brain.json），不是 README；战略读 docs/VISION.md；产品读 product/CONSTITUTION.md",
            "cli": "PYTHONPATH=. python scripts/ai_center.py brain",
            "api": "GET /api/erp/ai-center/brain",
            "iron_law": [
                "属于哪个 Architecture？",
                "属于哪个 Knowledge（entity UUID）？",
                "影响哪些 Module？",
                "有没有 Decision？",
                "答不出 → 不能 Merge",
            ],
            "vision_law": [
                "是否先服务泽众？",
                "能否封装？",
                "替代哪个真实岗位？",
            ],
            "product_law": [
                "如果明天卖给 100 家企业，这个设计还能成立吗？",
                "功能是否已进 FEATURE_REGISTRY？",
                "是否违反 product/CONSTITUTION.md？",
            ],
            "cpo_law": [
                "能不能帮助成交、续费、降低交付成本？",
                "有没有 ROI 卡片？",
                "泽众作为 Customer Zero 今天用了吗？",
            ],
        },
        "layers": arch.get("layers"),
        "ai_first": {
            "flow": "订单 → Context → Knowledge → AI → 数据库",
            "not": "订单 → 数据库（ERP First）",
        },
        "productization": {},
        "architecture": {
            "system_map": "ai-center/architecture/SYSTEM_MAP.md",
            "index": "ai-center/architecture/architecture_index.json",
            "ownership": "ai-center/architecture/ownership.json",
            "dependency_graph": "ai-center/architecture/dependency_graph.json",
            "vision": "docs/VISION.md",
            "constitution": "product/CONSTITUTION.md",
            "product": "product/PRODUCT_SPEC.md",
        },
        "decision": {
            "path": "ai-center/decisions/DECISION_LOG.json",
            "items": (decisions.get("decisions") or [])[:20],
        },
        "context": {
            "path": "ai-center/runtime/context.json",
            "summary": {
                "themes_today": context.get("themes_today"),
                "board": board.get("metrics") or context.get("board"),
                "review_waiting": len(context.get("review_waiting") or []),
            },
        },
        "knowledge": {
            "entities_path": "ai-center/knowledge/entities.json",
            "entity_count": len(ents.get("entities") or {}),
            "entities": {
                k: {"uuid": v.get("uuid"), "label": v.get("label"), "layer": v.get("layer"), "owner": v.get("owner")}
                for k, v in (ents.get("entities") or {}).items()
            },
        },
        "risk": {
            "path": "ai-center/risk/RISK_REGISTER.md",
            "open": risk.get("open") or [],
        },
        "dependency": {
            "path": "ai-center/architecture/dependency_graph.json",
            "edge_count": len(dep.get("edges") or []),
        },
        "review": {
            "semantic_latest": semantic or None,
            "impact_score_latest": impact or None,
            "objects_dir": "ai-center/reviews/objects/",
        },
        "memory": {
            "lessons": (memory.get("lessons") or [])[:8],
            "daily": (memory.get("daily_lines") or [])[:8],
        },
        "timeline": {
            "path": "ai-center/timeline/",
            "recent": timeline[-15:],
        },
        "ownership": {
            "path": "ai-center/architecture/ownership.json",
            "file_count": len(own.get("files") or {}),
        },
    }
    try:
        from .productization import build_product_snapshot

        brain["productization"] = build_product_snapshot()
    except Exception:  # noqa: BLE001
        brain["productization"] = {"path": "product/"}
    try:
        from .customer_zero import build_metrics

        brain["customer_zero"] = build_metrics()
    except Exception:  # noqa: BLE001
        brain["customer_zero"] = {"path": "customer-zero/"}
    try:
        from .group_business import build_group_snapshot

        brain["group_business"] = build_group_snapshot()
    except Exception:  # noqa: BLE001
        brain["group_business"] = {"path": "group-business/"}
    _write_json(CENTER / "brain" / "brain.json", brain)
    _write_json(RUNTIME / "brain.json", brain)
    (CENTER / "BRAIN.md").write_text(
        "# Project Brain\n\n"
        "> **定位**：AI Native Business OS（见 `docs/VISION.md`）\n\n"
        "> **所有 AI 启动第一步**：读机器对象，不是 README。\n\n"
        "```bash\nPYTHONPATH=. python scripts/ai_center.py brain\n```\n\n"
        f"- JSON：`ai-center/brain/brain.json`\n"
        f"- API：`GET /api/erp/ai-center/brain`\n"
        f"- 愿景：`docs/VISION.md`\n"
        f"- 更新：{_now()}\n\n"
        "## 六层\n\n"
        "1 Business · 2 Platform · 3 Presentation · 4 Organization · "
        "5 Project Brain · **6 AI Employees**\n\n"
        "口号：今天给泽众做 ERP；五年后卖 AI 员工与 AI 原生企业操作系统。\n",
        encoding="utf-8",
    )
    pointer = {
        "read": "ai-center/brain/brain.json",
        "cli": "PYTHONPATH=. python scripts/ai_center.py brain",
        "updated_at": _now(),
    }
    _write_json(RUNTIME / "brain_pointer.json", pointer)
    return brain


def sync_native() -> dict[str, Any]:
    ensure_native_dirs()
    out = {
        "entities": build_entities(),
        "ownership": build_ownership(),
        "architecture_index": build_architecture_index(),
        "brain": build_brain(),
    }
    return {"ok": True, "updated_at": _now(), "entity_count": len(out["entities"].get("entities") or {})}


def lookup_entity(q: str) -> dict[str, Any]:
    data = build_entities()
    q = (q or "").strip()
    ents = data.get("entities") or {}
    by_uuid = data.get("by_uuid") or {}
    if q in ents:
        return {"ok": True, "entity": ents[q]}
    if q in by_uuid:
        return {"ok": True, "entity": ents[by_uuid[q]]}
    # uuid prefix
    for uid, slug in by_uuid.items():
        if uid.startswith(q) or q in uid:
            return {"ok": True, "entity": ents[slug]}
    # label fuzzy
    ql = q.lower()
    for slug, e in ents.items():
        if ql in slug.lower() or ql in str(e.get("label") or "").lower():
            return {"ok": True, "entity": e}
    return {"ok": False, "error": f"entity not found: {q}"}
