"""AI Organization Center · 只读 API（与 ERP 业务解耦）。

GET /api/erp/ai-center/board
GET /api/erp/ai-center/doc?path=BOARD.md
GET /api/erp/ai-center/index
GET /api/erp/ai-center/context
GET /api/erp/ai-center/runtime?name=tasks.json
GET /api/erp/ai-center/graph?topic=overview
GET /api/erp/ai-center/impact?of=zezong/gjp_kpi.py
GET /api/erp/ai-center/guard
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CENTER = ROOT / "ai-center"
RUNTIME = CENTER / "runtime"

# 白名单相对路径（禁止任意读仓库）
ALLOWED_DOCS: dict[str, Path] = {
    "BOARD.md": CENTER / "BOARD.md",
    "README.md": CENTER / "README.md",
    "AGENTS.md": CENTER / "AGENTS.md",
    "knowledge/INDEX.md": CENTER / "knowledge" / "INDEX.md",
    "knowledge/graph.json": CENTER / "knowledge" / "graph.json",
    "knowledge/entities.json": CENTER / "knowledge" / "entities.json",
    "architecture/SYSTEM_MAP.md": CENTER / "architecture" / "SYSTEM_MAP.md",
    "architecture/dependency_graph.json": CENTER / "architecture" / "dependency_graph.json",
    "architecture/architecture_index.json": CENTER / "architecture" / "architecture_index.json",
    "architecture/ownership.json": CENTER / "architecture" / "ownership.json",
    "architecture/LAYERS.md": CENTER / "architecture" / "LAYERS.md",
    "BRAIN.md": CENTER / "BRAIN.md",
    "brain/brain.json": CENTER / "brain" / "brain.json",
    "knowledge/inventory.md": CENTER / "knowledge" / "inventory.md",
    "knowledge/purchase.md": CENTER / "knowledge" / "purchase.md",
    "knowledge/sales.md": CENTER / "knowledge" / "sales.md",
    "knowledge/permission.md": CENTER / "knowledge" / "permission.md",
    "knowledge/api.md": CENTER / "knowledge" / "api.md",
    "knowledge/UI_PARITY.md": CENTER / "knowledge" / "UI_PARITY.md",
    "knowledge/cutover.md": CENTER / "knowledge" / "cutover.md",
    "risk/RISK_REGISTER.md": CENTER / "risk" / "RISK_REGISTER.md",
    "risk/INDEX.md": CENTER / "risk" / "INDEX.md",
    "memory/INDEX.md": CENTER / "memory" / "INDEX.md",
    "memory/lessons.json": CENTER / "memory" / "lessons.json",
    "decisions/DECISION_LOG.md": CENTER / "decisions" / "DECISION_LOG.md",
    "decisions/DECISION_LOG.json": CENTER / "decisions" / "DECISION_LOG.json",
}

ALLOWED_RUNTIME = {
    "agents.json",
    "tasks.json",
    "reviews.json",
    "memory.json",
    "risk.json",
    "board.json",
    "context.json",
    "decisions.json",
    "knowledge_graph.json",
    "dependency_graph.json",
    "guard_latest.json",
    "entities.json",
    "ownership.json",
    "architecture_index.json",
    "brain.json",
    "brain_pointer.json",
    "timeline.json",
    "impact_score_latest.json",
    "semantic_review_latest.json",
    "product.json",
    "customer_zero.json",
    "group_business.json",
    "replace.json",
    "wartime.json",
    "ai_factory.json",
    "hardware_daily.json",
    "aiops.json",
    "model_registry.json",
}

# 面板导航（Replace 默认第一：老板看距离卸载管家婆）
NAV_SECTIONS: list[dict[str, str]] = [
    {"id": "replace", "title": "替代进度", "path": "runtime/replace.json"},
    {"id": "factory", "title": "工厂健康", "path": "runtime/ai_factory.json"},
    {"id": "wartime", "title": "AI生产线", "path": "runtime/wartime.json"},
    {"id": "roi", "title": "省时账本", "path": "runtime/customer_zero.json"},
    {"id": "group", "title": "集团经营", "path": "runtime/group_business.json"},
    {"id": "brain", "title": "Brain", "path": "runtime/brain.json"},
    {"id": "context", "title": "Context", "path": "runtime/context.json"},
    {"id": "board", "title": "看板", "path": "BOARD.md"},
    {"id": "knowledge", "title": "Knowledge", "path": "knowledge/entities.json"},
    {"id": "architecture", "title": "Architecture", "path": "architecture/LAYERS.md"},
    {"id": "risk", "title": "风险", "path": "risk/RISK_REGISTER.md"},
    {"id": "review", "title": "Review", "path": "reviews"},
    {"id": "memory", "title": "Memory", "path": "memory/INDEX.md"},
    {"id": "decisions", "title": "决策", "path": "decisions/DECISION_LOG.md"},
    {"id": "agents", "title": "工位", "path": "AGENTS.md"},
]


def _safe_read(rel: str) -> tuple[bool, str, str]:
    key = (rel or "").strip().lstrip("./")
    while key.startswith("../"):
        key = key[3:]
    if key.startswith("runtime/"):
        name = key.split("/", 1)[1]
        if name not in ALLOWED_RUNTIME:
            return False, "", f"不允许读取 runtime: {name}"
        path = (RUNTIME / name).resolve()
        try:
            path.relative_to(RUNTIME.resolve())
        except ValueError:
            return False, "", "越界"
        if not path.is_file():
            return False, key, f"文件不存在: {key}"
        return True, key, path.read_text(encoding="utf-8")
    if key not in ALLOWED_DOCS and not key.startswith("reviews/"):
        return False, "", f"不允许读取: {key}"
    if key.startswith("reviews/"):
        name = Path(key).name
        if name.endswith(".json"):
            path = (CENTER / "reviews" / "objects" / name).resolve()
            base = (CENTER / "reviews" / "objects").resolve()
        else:
            if not name.endswith(".md") or ".." in key or "/" in name:
                return False, "", "非法 review 路径"
            path = (CENTER / "reviews" / name).resolve()
            base = (CENTER / "reviews").resolve()
        try:
            path.relative_to(base)
        except ValueError:
            return False, "", "越界"
    else:
        path = ALLOWED_DOCS[key]
    if not path.is_file():
        return False, key, f"文件不存在: {key}"
    return True, key, path.read_text(encoding="utf-8")


def _list_reviews() -> list[dict[str, str]]:
    d = CENTER / "reviews"
    if not d.is_dir():
        return []
    out = []
    objs = CENTER / "reviews" / "objects"
    if objs.is_dir():
        for p in sorted(objs.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            out.append({"name": p.name, "path": f"reviews/{p.name}", "format": "object"})
    for p in sorted(d.glob("*.md"), key=lambda x: x.stat().st_mtime, reverse=True):
        out.append({"name": p.name, "path": f"reviews/{p.name}", "format": "markdown"})
    return out[:80]


def handle_ai_center_get(
    path: str,
    query: dict[str, list[str]],
    user: str,
) -> dict[str, Any] | None:
    """若命中 ai-center 路由则返回 dict，否则 None。"""
    if not path.startswith("/api/erp/ai-center"):
        return None

    def q1(k: str, default: str = "") -> str:
        return (query.get(k) or [default])[0]

    if path in {"/api/erp/ai-center", "/api/erp/ai-center/", "/api/erp/ai-center/index"}:
        return {
            "ok": True,
            "user": user,
            "nav": NAV_SECTIONS,
            "reviews": _list_reviews(),
            "center": str(CENTER),
            "runtime": sorted(ALLOWED_RUNTIME),
            "boot": "GET /api/erp/ai-center/brain",
        }

    if path == "/api/erp/ai-center/context":
        from .ai_org_runtime import build_context

        agent = q1("agent")
        # 从登录名粗映射
        if not agent and user:
            u = user.lower()
            for key in ("chatgpt", "cursor", "codex", "claude", "marvis", "qclaw"):
                if key in u:
                    agent = key
                    break
        ctx = build_context(agent=agent)
        ctx["user"] = user
        return ctx

    if path == "/api/erp/ai-center/brain":
        from .ai_native import build_brain

        brain = build_brain()
        brain["user"] = user
        return brain

    if path == "/api/erp/ai-center/entity":
        from .ai_native import lookup_entity

        return {**lookup_entity(q1("id") or q1("q")), "user": user}

    if path == "/api/erp/ai-center/semantic-review":
        from .ai_native import semantic_review

        files = [x for x in q1("files").split(",") if x.strip()] or None
        return {**semantic_review(files, agent=q1("agent") or "api"), "user": user}

    if path == "/api/erp/ai-center/impact-score":
        from .ai_native import change_impact_score

        files = [x for x in q1("files").split(",") if x.strip()] or None
        return {**change_impact_score(files), "user": user}

    if path == "/api/erp/ai-center/timeline":
        from .ai_native import load_timeline

        return {"ok": True, "events": load_timeline(limit=int(q1("limit") or "40")), "user": user}

    if path == "/api/erp/ai-center/product":
        from .productization import build_product_snapshot

        return {**build_product_snapshot(), "user": user}

    if path == "/api/erp/ai-center/feature":
        from .productization import feature_lookup, load_feature_registry

        fid = q1("id")
        if fid:
            return {**feature_lookup(fid), "user": user}
        return {"ok": True, "registry": load_feature_registry(), "user": user}

    if path in {"/api/erp/ai-center/roi", "/api/erp/ai-center/customer-zero"}:
        from .customer_zero import build_metrics

        return {**build_metrics(), "user": user}

    if path == "/api/erp/ai-center/replace":
        from .customer_zero import build_replace_snapshot

        return {**build_replace_snapshot(), "user": user}

    if path == "/api/erp/ai-center/wartime":
        from .ai_wartime import build_wartime_snapshot

        return {**build_wartime_snapshot(), "user": user}

    if path == "/api/erp/ai-center/factory":
        from .ai_factory import build_factory_snapshot, hardware_daily_report

        if q1("mode") == "hardware":
            return {**hardware_daily_report(), "user": user}
        return {**build_factory_snapshot(), "user": user}

    if path == "/api/erp/ai-center/group":
        from .group_business import build_group_snapshot, route_preview

        cust = q1("customer")
        if cust:
            return {**route_preview(cust, q1("proposed")), "user": user}
        return {**build_group_snapshot(), "user": user}

    if path == "/api/erp/ai-center/runtime":
        name = q1("name", "board.json")
        ok, key, text = _safe_read(f"runtime/{name}")
        if not ok:
            return {"ok": False, "error": text, "user": user}
        try:
            import json

            return {"ok": True, "path": key, "data": json.loads(text), "user": user}
        except Exception:  # noqa: BLE001
            return {"ok": True, "path": key, "raw": text, "user": user}

    if path == "/api/erp/ai-center/graph":
        from .ai_org_runtime import graph_search

        return {**graph_search(q1("topic")), "user": user}

    if path == "/api/erp/ai-center/impact":
        from .ai_org_runtime import impact_of

        return {**impact_of(q1("of")), "user": user}

    if path == "/api/erp/ai-center/guard":
        from .ai_org_runtime import architecture_guard

        files = [x for x in q1("files").split(",") if x.strip()] or None
        return {**architecture_guard(files=files), "user": user}

    if path == "/api/erp/ai-center/board":
        try:
            import subprocess
            import sys

            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "ai_center.py"), "board"],
                cwd=str(ROOT),
                capture_output=True,
                timeout=30,
                check=False,
            )
        except Exception:  # noqa: BLE001
            pass
        ok, key, text = _safe_read("BOARD.md")
        if not ok:
            return {"ok": False, "error": text, "user": user}
        return {"ok": True, "path": key, "markdown": text, "user": user}

    if path == "/api/erp/ai-center/doc":
        rel = q1("path")
        if rel == "reviews" or rel == "reviews/":
            return {"ok": True, "path": "reviews", "reviews": _list_reviews(), "user": user}
        ok, key, text = _safe_read(rel)
        if not ok:
            return {"ok": False, "error": text, "user": user}
        if key.endswith(".json"):
            try:
                import json

                return {"ok": True, "path": key, "data": json.loads(text), "markdown": text, "user": user}
            except Exception:  # noqa: BLE001
                pass
        return {"ok": True, "path": key, "markdown": text, "user": user}

    return {"ok": False, "error": f"unknown ai-center route: {path}", "user": user}
