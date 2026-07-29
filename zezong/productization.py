"""Productization Layer · TASK-CHATGPT-0005

泽众是第一位客户，不是唯一客户。
product/ 规格 + Registry；宪法由 Guard 强制。
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PRODUCT = ROOT / "product"
RUNTIME = ROOT / "ai-center" / "runtime"
PLUGINS = ROOT / "plugins"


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


def load_feature_registry() -> dict[str, Any]:
    return _read_json(PRODUCT / "FEATURE_REGISTRY.json", {"features": {}})


def load_constitution_text() -> str:
    p = PRODUCT / "CONSTITUTION.md"
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def list_plugins() -> list[dict[str, Any]]:
    out = []
    if not PLUGINS.is_dir():
        return out
    for d in sorted(PLUGINS.iterdir()):
        if not d.is_dir():
            continue
        meta = _read_json(d / "plugin.json", {})
        if meta:
            out.append(meta)
    return out


def build_product_snapshot() -> dict[str, Any]:
    features = load_feature_registry()
    snap = {
        "ok": True,
        "updated_at": _now(),
        "schema": "zzerp-productization-v1",
        "slogan": "泽众是第一位客户，而不是唯一客户。",
        "phase": "Product Native",
        "constitution": "product/CONSTITUTION.md",
        "vision": "docs/VISION.md",
        "hundred_companies_question": "如果明天卖给 100 家企业，这个设计还能成立吗？",
        "feature_count": len((features.get("features") or {})),
        "features": features.get("features") or {},
        "editions": ["basic", "professional", "enterprise"],
        "plugins": list_plugins(),
        "marketplace": _read_json(PRODUCT / "MARKETPLACE_CATALOG.json", {}),
        "license_model": _read_json(PRODUCT / "LICENSE_MODEL.json", {}),
        "billing_model": _read_json(PRODUCT / "BILLING_MODEL.json", {}),
        "tenant_model": _read_json(PRODUCT / "TENANT_MODEL.json", {}),
        "ai_capabilities": _read_json(PRODUCT / "AI_CAPABILITY_REGISTRY.json", {}),
        "paths": {
            "spec": "product/PRODUCT_SPEC.md",
            "constitution": "product/CONSTITUTION.md",
            "pricing": "product/PRICING.md",
            "roadmap": "product/ROADMAP.md",
        },
    }
    _write_json(RUNTIME / "product.json", snap)
    return snap


def constitution_guard(files: list[str], text: str) -> list[dict[str, str]]:
    """返回 fails 列表（id/name/msg）。"""
    fails: list[dict[str, str]] = []
    joined = "\n".join(files)

    # 新业务 py 却无 feature registry 变更：warn 级在外；这里抓硬违规
    # 泽众路径写死进新模块
    if re.search(r"泽众人效管理系统", text or "") and any(
        f.startswith("zezong/") and f.endswith(".py") for f in files
    ):
        # 允许 config/default hub 引用；若同时改了新文件且无 tenant 字样则失败过严——改为：plugins 外新增且含绝对 hub 路径
        if any(f.startswith("plugins/") for f in files):
            fails.append(
                {
                    "id": "AG-CONST-02",
                    "name": "宪法§2 多租户",
                    "msg": "插件不得写死泽众资料库绝对路径；用 Tenant 配置",
                }
            )

    # 单模型写死
    if re.search(r"if\s+.*model\s*==\s*['\"]chatgpt['\"]|ONLY_CHATGPT|must_use_chatgpt", text or "", re.I):
        fails.append(
            {
                "id": "AG-CONST-03",
                "name": "宪法§3 AI 可替换",
                "msg": "禁止把单一模型厂商写死进业务分支；用 AI_CAPABILITY_REGISTRY",
            }
        )

    # 行业名写死进 zezong 内核（帽子/连接器等作为业务模块文件名）
    for f in files:
        if f.startswith("zezong/") and re.search(r"cap_industry|hat_industry|connector_industry", f, re.I):
            fails.append(
                {
                    "id": "AG-CONST-09",
                    "name": "宪法§9 插件优于写死",
                    "msg": f"行业逻辑请放 plugins/：{f}",
                }
            )

    # 宣称可售/SaaS 但无 product 更新
    if re.search(r"正式对外售卖|已经是\s*SaaS|Marketplace\s*已上线收费", text or ""):
        if "product/" not in joined and "REPLACE_READY" not in (text or ""):
            fails.append(
                {
                    "id": "AG-CONST-11",
                    "name": "宪法§11 诚实闸门",
                    "msg": "对外可售叙事须对照 product/ 与停租闸门，禁止伪完成",
                }
            )

    # 新功能目录但未改 FEATURE_REGISTRY
    code_touch = [f for f in files if f.startswith("zezong/") and f.endswith(".py")]
    if code_touch and "product/FEATURE_REGISTRY.json" not in files:
        # 仅当新增文件时严格
        # 简化：若 diff 含 ai_marketplace / billing_engine 实现文件
        if any(re.search(r"marketplace|billing_engine|license_center|plugin_runtime", f) for f in code_touch):
            fails.append(
                {
                    "id": "AG-CONST-08",
                    "name": "宪法§8 Feature 必须登记",
                    "msg": "产品化相关实现必须同步更新 product/FEATURE_REGISTRY.json",
                }
            )

    return fails


def feature_lookup(feature_id: str) -> dict[str, Any]:
    reg = load_feature_registry().get("features") or {}
    fid = (feature_id or "").strip()
    if fid in reg:
        return {"ok": True, "id": fid, "feature": reg[fid]}
    # fuzzy
    for k, v in reg.items():
        if fid.lower() in k.lower() or fid.lower() in str(v.get("title") or "").lower():
            return {"ok": True, "id": k, "feature": v}
    return {"ok": False, "error": f"feature not found: {fid}"}
