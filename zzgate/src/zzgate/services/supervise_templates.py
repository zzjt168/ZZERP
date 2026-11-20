"""监管端权限模板（必做包 AD）：老板 / 运营 / 仓管只读套装。

泽众侧监管账号角色预设；禁止录入写路径、不增加 ERP 席位。
旁路只读目录接口。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

__all__ = [
    "SUPERVISE_TEMPLATE_IDS",
    "SUPERVISE_TEMPLATES",
    "get_supervise_template",
    "list_supervise_templates",
]

SUPERVISE_TEMPLATE_IDS = ("boss", "ops", "warehouse")

# 只读 scopes；一律不含 ops:admin / 写路径
SUPERVISE_TEMPLATES: dict[str, dict[str, Any]] = {
    "boss": {
        "template_id": "boss",
        "label": "老板只读套装",
        "description": "经营总览、应收、资金与日报；只监管不录入",
        "role": "supervise_boss",
        "scopes": sorted(
            {
                "summary:read",
                "finance:read",
                "balance:read",
                "orders:read",
                "stock:read",
                "products:read",
                "partners:read",
                "meta:read",
            }
        ),
        "can_write_erp": False,
        "can_enter_docs": False,
        "can_ai_write_source": False,
        "menus": [
            "经营日报",
            "销收欠库存",
            "应收催收",
            "资金账户",
            "席位降本摘要",
        ],
    },
    "ops": {
        "template_id": "ops",
        "label": "运营只读套装",
        "description": "订单履约、客户档案、销售排行；只监管不录入",
        "role": "supervise_ops",
        "scopes": sorted(
            {
                "orders:read",
                "partners:read",
                "summary:read",
                "stock:read",
                "products:read",
                "movements:read",
                "meta:read",
            }
        ),
        "can_write_erp": False,
        "can_enter_docs": False,
        "can_ai_write_source": False,
        "menus": [
            "待发货待开单",
            "客户档案",
            "销售排行",
            "出入库流水",
            "工厂工序卡",
        ],
    },
    "warehouse": {
        "template_id": "warehouse",
        "label": "仓管只读套装",
        "description": "库存、安全缺口、齐套、临期；只监管不录入",
        "role": "supervise_warehouse",
        "scopes": sorted(
            {
                "stock:read",
                "products:read",
                "orders:read",
                "movements:read",
                "summary:read",
                "meta:read",
            }
        ),
        "can_write_erp": False,
        "can_enter_docs": False,
        "can_ai_write_source": False,
        "menus": [
            "多仓库存",
            "安全库存缺口",
            "齐套缺口",
            "批次临期",
            "调拨在途",
        ],
    },
}


def utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_supervise_template(template_id: str) -> dict[str, Any] | None:
    key = (template_id or "").strip().lower()
    tpl = SUPERVISE_TEMPLATES.get(key)
    return dict(tpl) if tpl else None


def list_supervise_templates(
    *,
    template_id: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    if template_id:
        one = get_supervise_template(template_id)
        items = [one] if one else []
    else:
        items = [dict(SUPERVISE_TEMPLATES[k]) for k in SUPERVISE_TEMPLATE_IDS]
    return {
        "report": "supervise_templates",
        "items": items,
        "count": len(items),
        "template_ids": list(SUPERVISE_TEMPLATE_IDS),
        "guards": {
            "can_write_erp": False,
            "can_enter_docs": False,
            "can_ai_write_source": False,
            "note": "监管端只读套装；禁止写入原 ERP / 禁止 AI 直写原库",
        },
        "generated_at": utc_now_iso(now),
        "readonly": True,
    }
