"""Group Business Engine · Multi Legal Entity（TASK-CHATGPT-0007）

不是 Multi Tenant。是 Group → Legal Entity → 业务共享、财务主体不同。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
GB = ROOT / "group-business"
RUNTIME = ROOT / "ai-center" / "runtime"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_entities() -> dict[str, Any]:
    return _read_json(GB / "LEGAL_ENTITIES.json", {})


def list_exceptions(status: str = "open") -> list[dict[str, Any]]:
    d = GB / "exceptions"
    if not d.is_dir():
        return []
    out = []
    for p in sorted(d.glob("EX-*.json")):
        j = _read_json(p, {})
        if not j:
            continue
        if status and j.get("status") != status:
            continue
        out.append(j)
    return out


def list_cases() -> list[dict[str, Any]]:
    d = GB / "cases"
    if not d.is_dir():
        return []
    return [_read_json(p, {}) for p in sorted(d.glob("CASE-*.json")) if _read_json(p, {})]


def route_preview(customer: str, proposed_entity: str = "") -> dict[str, Any]:
    """最小路由预览：读样例或历史偏好文件。"""
    examples = GB / "routing" / "examples"
    customer = (customer or "").strip()
    for p in examples.glob("*.json") if examples.is_dir() else []:
        j = _read_json(p, {})
        if customer and customer in str(j.get("customer") or ""):
            return {"ok": True, "source": str(p.relative_to(ROOT)), "routing": j}
    # 默认：无历史则提示建档
    ents = load_entities().get("legal_entities") or []
    default = next((e for e in ents if e.get("entity_id") == "le_zezong"), None)
    return {
        "ok": True,
        "source": "default",
        "routing": {
            "customer": customer or "(unknown)",
            "proposed_entity": proposed_entity or (default or {}).get("entity_id"),
            "ai_alert": {
                "risk_stars": 3,
                "message": "无客户主体偏好档案；请先维护 Preferred Entity，禁止只用备注。",
                "block_recommended": False,
            },
        },
    }


def build_group_snapshot() -> dict[str, Any]:
    ents = load_entities()
    cases = list_cases()
    ex = list_exceptions("open")
    pending_invoice = 0
    pending_pay = 0
    for c in cases:
        ff = c.get("four_flows") or {}
        if not (ff.get("invoice") or {}).get("ok", True):
            pending_invoice += 1
        if not (ff.get("money") or {}).get("ok", True):
            pending_pay += 1
    snap = {
        "ok": True,
        "updated_at": _now(),
        "schema": "zzerp-group-business-v1",
        "model": "multi_legal_entity",
        "not": "multi_tenant_isolation",
        "slogan": "管业务走没走对，不是只管账记没记对",
        "group": ents.get("group"),
        "legal_entity_count": len(ents.get("legal_entities") or []),
        "legal_entities": ents.get("legal_entities") or [],
        "boss_home": {
            "cases_running": len(cases),
            "pending_invoice": pending_invoice,
            "pending_payment": pending_pay,
            "exceptions_open": len(ex),
            "ai_suggestions": sum(1 for e in ex if e.get("ai_suggestion")),
        },
        "exceptions_open": ex,
        "cases": [{"id": c.get("business_case_id"), "title": c.get("title"), "entity": c.get("legal_entity_id")} for c in cases],
        "paths": {
            "readme": "group-business/README.md",
            "entities": "group-business/LEGAL_ENTITIES.json",
            "routing": "group-business/ENTITY_ROUTING.md",
            "case": "group-business/BUSINESS_CASE.md",
            "four_flows": "group-business/FOUR_FLOWS.md",
            "exceptions": "group-business/EXCEPTION_CENTER.md",
            "boss_home": "group-business/BOSS_HOME_GROUP.md",
        },
        "constitution_article": 13,
    }
    _write_json(RUNTIME / "group_business.json", snap)
    _write_json(GB / "metrics.json", snap)
    return snap


def constitution_group_guard(files: list[str], text: str) -> list[dict[str, str]]:
    fails: list[dict[str, str]] = []
    # 把集团业务当成纯多租户隔离来设计
    if any("tenant" in f.lower() and "group-business" not in f for f in files):
        if "完全隔离" in (text or "") and "Legal Entity" not in (text or "") and "legal_entity" not in (text or ""):
            if any("zezong" in f or "erp_store" in f for f in files):
                fails.append(
                    {
                        "id": "AG-GROUP-01",
                        "name": "集团≠多租户",
                        "msg": "泽众集团要用 Multi Legal Entity（业务共享）；勿用 Tenant 完全隔离模型硬套兄弟公司",
                    }
                )
    # 备注当路由
    if ("备注" in (text or "") and ("泽连发" in (text or "") or "哪个公司开" in (text or ""))) and "ENTITY_ROUTING" not in (text or ""):
        if any(f.endswith((".py", ".html")) for f in files):
            fails.append(
                {
                    "id": "AG-GROUP-02",
                    "name": "禁止备注当主体路由",
                    "msg": "主体路由走 Entity Routing / Preferred Entity，禁止备注『泽连发』当真相",
                }
            )
    # 新单据逻辑无 business_case 意识（启发式）
    if any("erp_store.py" in f for f in files) and "create_document" in (text or ""):
        if "business_case" not in (text or "") and "legal_entity" not in (text or ""):
            # warn-level only for now — return as fail only if explicitly adding new doc types without case
            pass
    return fails
