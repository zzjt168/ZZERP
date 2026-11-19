"""客户接入自检清单 · M0 勘查 10 项（包 F）.

输出可勾选报告（JSON / Markdown）。条目对齐技术文档 §10–§12 勘查口径，
不含真实客户数据。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Iterable

__all__ = [
    "M0_CHECKLIST_VERSION",
    "M0_ITEMS",
    "M0ChecklistItem",
    "M0ChecklistReport",
    "build_m0_checklist_report",
    "report_to_json",
    "report_to_markdown",
]

M0_CHECKLIST_VERSION = "2026.11.19.1"

# 固定 10 项 · 现场勘查勾选
M0_ITEMS: tuple[dict[str, str], ...] = (
    {
        "id": "m0-01",
        "title": "ERP 产品与版本确认",
        "description": "确认管家婆（或其它进销存）产品线与版本号，判断本地 SQL Server / 云版路径。",
    },
    {
        "id": "m0-02",
        "title": "取数方式确认",
        "description": "书面确认旁路只读：还原库 / 只读账号直连 / 导出上传；禁止写原库。",
    },
    {
        "id": "m0-03",
        "title": "只读账号与网络可达",
        "description": "只读账号已建、网段/VPN 可达、连接超时与权限边界测通（无生产密钥入库）。",
    },
    {
        "id": "m0-04",
        "title": "核心表探测完成",
        "description": "商品 / 往来 / 仓库 / 单据头行等核心表已用 GjpProbe（或现场探测）出报告。",
    },
    {
        "id": "m0-05",
        "title": "字段映射草案",
        "description": "mapping YAML 草案已填，并通过映射向导相对探测报告校验。",
    },
    {
        "id": "m0-06",
        "title": "财务口径签字",
        "description": "销售额 / 毛利 / 欠款 / 账龄起算日等口径已与客户财务确认并版本化。",
    },
    {
        "id": "m0-07",
        "title": "仓库与门店范围",
        "description": "纳入同步的仓库 / 门店清单与排除范围书面确认。",
    },
    {
        "id": "m0-08",
        "title": "历史明细保留期",
        "description": "单据与流水保留期、冷热分离策略与客户约定一致。",
    },
    {
        "id": "m0-09",
        "title": "部署形态确认",
        "description": "客户本地机房 / 我方单机旁路 / 公网暴露评估已定，含备份演练责任方。",
    },
    {
        "id": "m0-10",
        "title": "安全与法务边界",
        "description": "数据不出客户约定边界、AI 建议不入账、旁路只读书面确认；法务审阅状态勾选。",
    },
)


@dataclass
class M0ChecklistItem:
    id: str
    title: str
    description: str
    checked: bool = False
    note: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "checked": self.checked,
            "note": self.note,
            "checkbox": "[x]" if self.checked else "[ ]",
        }


@dataclass
class M0ChecklistReport:
    version: str
    tenant_code: str
    items: list[M0ChecklistItem] = field(default_factory=list)
    ready_for_m1: bool = False

    def as_dict(self) -> dict[str, Any]:
        checked = sum(1 for i in self.items if i.checked)
        total = len(self.items)
        return {
            "checklist": "M0",
            "version": self.version,
            "tenant_code": self.tenant_code,
            "total": total,
            "checked_count": checked,
            "unchecked_count": total - checked,
            "ready_for_m1": self.ready_for_m1,
            "items": [i.as_dict() for i in self.items],
        }


def build_m0_checklist_report(
    *,
    tenant_code: str = "demo-tenant",
    checked_ids: Iterable[str] | None = None,
    notes: dict[str, str] | None = None,
    checked_map: dict[str, bool] | None = None,
) -> M0ChecklistReport:
    """Build 10-item M0 report. Pass checked ids or a full id→bool map."""
    notes = notes or {}
    id_set = {str(x).strip() for x in (checked_ids or []) if str(x).strip()}
    cmap = {str(k): bool(v) for k, v in (checked_map or {}).items()}

    known = {item["id"] for item in M0_ITEMS}
    unknown = (id_set | set(cmap)) - known
    if unknown:
        raise ValueError(f"unknown M0 item id(s): {sorted(unknown)}")

    items: list[M0ChecklistItem] = []
    for spec in M0_ITEMS:
        iid = spec["id"]
        if iid in cmap:
            checked = cmap[iid]
        else:
            checked = iid in id_set
        items.append(
            M0ChecklistItem(
                id=iid,
                title=spec["title"],
                description=spec["description"],
                checked=checked,
                note=str(notes.get(iid) or ""),
            )
        )

    ready = all(i.checked for i in items)
    return M0ChecklistReport(
        version=M0_CHECKLIST_VERSION,
        tenant_code=tenant_code,
        items=items,
        ready_for_m1=ready,
    )


def report_to_json(report: M0ChecklistReport) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2)


def report_to_markdown(report: M0ChecklistReport) -> str:
    d = report.as_dict()
    lines = [
        f"# M0 客户接入自检清单 · {d['tenant_code']}",
        "",
        f"- 版本：`{d['version']}`",
        f"- 进度：{d['checked_count']}/{d['total']}",
        f"- 可进 M1：{'是' if d['ready_for_m1'] else '否'}",
        "",
        "| 勾选 | ID | 项 | 说明 | 备注 |",
        "|------|----|----|------|------|",
    ]
    for it in report.items:
        note = it.note.replace("|", "\\|") if it.note else ""
        lines.append(
            f"| {it.as_dict()['checkbox']} | `{it.id}` | {it.title} | {it.description} | {note} |"
        )
    lines.append("")
    return "\n".join(lines)
