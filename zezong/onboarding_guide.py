"""新手入门 —— 对齐管家婆「建档案 → 录期初 → 做业务 → 看报表」。

让新员工按精髓上手：先主数据，再期初，再开单过账，最后看报表。
进度：自动统计账套现状 + 可选「我已完成」勾选（落库 onboarding_progress）。
"""
from __future__ import annotations

from typing import Any

from .erp_store import ErpStore

SETTING_KEY = "onboarding_progress"

# 四步 + 子任务（goto = 菜单 id 或 module 提示）
GUIDE_STEPS: list[dict[str, Any]] = [
    {
        "id": "archives",
        "title": "建档案",
        "blurb": "先把人、货、客户、供应商建齐——没有主数据，后面开单全是空转。",
        "tasks": [
            {
                "id": "emp",
                "title": "新增员工（操作员）",
                "desc": "给每位同事建操作员账号，挂岗位权限。账号尽量与管家婆一致，方便无感切换。",
                "goto": {"type": "menu", "id": "operator", "title": "操作员"},
                "auto": "operators",
            },
            {
                "id": "goods",
                "title": "新增商品",
                "desc": "商品货号、名称、成本/售价建档；后续出入库都认正式货号。",
                "goto": {"type": "menu", "id": "goods_list", "title": "商品信息"},
                "auto": "products",
            },
            {
                "id": "customer",
                "title": "新增客户",
                "desc": "客户档案是销售订单、应收、对账的基础。",
                "goto": {"type": "menu", "id": "customer_list", "title": "客户"},
                "auto": "customers",
            },
            {
                "id": "supplier",
                "title": "新增供应商",
                "desc": "供应商档案支撑进货订单、应付、对账。",
                "goto": {"type": "menu", "id": "supplier_list", "title": "供应商"},
                "auto": "suppliers",
            },
            {
                "id": "finance_arch",
                "title": "财务科目 / 结算账户",
                "desc": "费用类型、收入类型、结算账户等基础档案（档案中心）。",
                "goto": {"type": "menu", "id": "a_settle", "title": "结算账户"},
                "auto": "archives",
            },
        ],
    },
    {
        "id": "opening",
        "title": "录期初",
        "blurb": "正式开业前，把期初库存、往来欠款摸清；也可一键吸收管家婆存量。",
        "tasks": [
            {
                "id": "stock0",
                "title": "期初库存",
                "desc": "用「其他入库」或吸收管家婆，把仓库实存录进系统。",
                "goto": {"type": "doc", "doc_type": "other_in", "title": "其他入库单"},
                "auto": "inventory",
            },
            {
                "id": "absorb",
                "title": "吸收管家婆（可选）",
                "desc": "已有管家婆账套时，用顶部「吸收管家婆」拉商品/库存/往来，少手工录入。",
                "goto": {"type": "action", "id": "absorb", "title": "吸收管家婆"},
                "auto": "products",
            },
            {
                "id": "arap0",
                "title": "了解应收应付口径",
                "desc": "应收≈已出库−收款；应付≈已入库−付款。详见经营参谋/报表。",
                "goto": {"type": "module", "module": "advisor", "title": "经营参谋"},
                "auto": None,
            },
        ],
    },
    {
        "id": "business",
        "title": "做业务",
        "blurb": "铁律：销售开单不出库；采购开单不收货；动库存只有仓库。",
        "tasks": [
            {
                "id": "so",
                "title": "下销售订单",
                "desc": "销售岗开销订并过账（只占可用，不动实际库存）。",
                "goto": {"type": "doc", "doc_type": "so", "title": "销售订单"},
                "auto": "so_confirmed",
            },
            {
                "id": "ship",
                "title": "仓库转销售单并过账",
                "desc": "仓库把销订转出库单过账——这时才减实际库存、起应收。",
                "goto": {"type": "doc", "doc_type": "outbound", "title": "销售单"},
                "auto": "outbound_confirmed",
            },
            {
                "id": "po",
                "title": "下进货订单 / 入库",
                "desc": "采购开进货订；仓库转进货单过账加库存。",
                "goto": {"type": "doc", "doc_type": "po", "title": "进货订单"},
                "auto": "po_or_inbound",
            },
            {
                "id": "cash",
                "title": "收款 / 付款",
                "desc": "财务开收款单、付款单并过账，冲减应收应付。",
                "goto": {"type": "doc", "doc_type": "receipt", "title": "收款单"},
                "auto": "cash_confirmed",
            },
            {
                "id": "ai_order",
                "title": "试试 AI 助手录单",
                "desc": "一句话生成销售/采购草稿，核对后再过账。",
                "goto": {"type": "module", "module": "ai_order", "title": "AI助手录单"},
                "auto": None,
            },
        ],
    },
    {
        "id": "reports",
        "title": "看报表",
        "blurb": "业务跑起来后，用报表核对库存、销售、往来——从记流水变成看生意。",
        "tasks": [
            {
                "id": "stock_r",
                "title": "库存查询",
                "desc": "看实际库存与可用（销订占用）。",
                "goto": {"type": "menu", "id": "stock_query", "title": "实时库存查询"},
                "auto": "inventory",
            },
            {
                "id": "sales_r",
                "title": "销售分析 / 对账",
                "desc": "客户销售、客户对账抽查。",
                "goto": {"type": "menu", "id": "sales_analysis", "title": "销售分析"},
                "auto": "outbound_confirmed",
            },
            {
                "id": "flow_doc",
                "title": "读懂业务闭环（必读）",
                "desc": "销订→出库→收款的表级流转与状态机，帮助理解「为什么这样设计」。",
                "goto": {"type": "doc_help", "id": "core_flow", "title": "业务闭环说明"},
                "auto": None,
            },
        ],
    },
]


def _counts(store: ErpStore) -> dict[str, Any]:
    overview = {}
    try:
        overview = store.dashboard(period="month") or {}
    except Exception:  # noqa: BLE001
        overview = {}
    products = 0
    try:
        products = len(store.list_products() or [])
    except Exception:  # noqa: BLE001
        products = int(overview.get("product_count") or 0)
    customers = suppliers = 0
    try:
        customers = len(store.list_partners("customer") or [])
        suppliers = len(store.list_partners("supplier") or [])
    except Exception:  # noqa: BLE001
        pass
    inv_n = 0
    try:
        rows = store.inventory_rows() or []
        inv_n = sum(1 for r in rows if abs(float(r.get("qty") or r.get("stock_qty") or 0)) > 1e-9)
    except Exception:  # noqa: BLE001
        pass
    def _doc_n(dtype: str) -> int:
        try:
            return len(store.list_documents(dtype, limit=5, status="confirmed") or [])
        except Exception:  # noqa: BLE001
            return 0

    ops_n = 0
    try:
        from .operators_store import OperatorsStore

        ops_n = len(OperatorsStore(store).list_operators(include_disabled=False) or [])
    except Exception:  # noqa: BLE001
        ops_n = 0
    arch_n = 0
    try:
        from .archive_store import ArchiveStore

        arch = ArchiveStore(store)
        for kind in ("settle", "expense", "income", "acct"):
            try:
                data = arch.list(kind) or {}
                rows = data.get("rows") if isinstance(data, dict) else data
                arch_n += len(rows or [])
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass
    return {
        "operators": ops_n,
        "products": products,
        "customers": customers,
        "suppliers": suppliers,
        "inventory": inv_n,
        "archives": arch_n,
        "so_confirmed": _doc_n("so"),
        "outbound_confirmed": _doc_n("outbound"),
        "po_or_inbound": _doc_n("po") + _doc_n("inbound"),
        "cash_confirmed": _doc_n("receipt") + _doc_n("payment"),
        "overview": overview,
    }


def _auto_done(auto_key: str | None, counts: dict[str, Any]) -> bool:
    if not auto_key:
        return False
    n = counts.get(auto_key)
    if isinstance(n, (int, float)):
        if auto_key == "operators":
            return n >= 2  # 至少除老板外还有人或多人
        return n > 0
    return False


def build_guide(store: ErpStore, *, user: str = "") -> dict[str, Any]:
    counts = _counts(store)
    checked = store.get_setting(SETTING_KEY, {}) or {}
    if not isinstance(checked, dict):
        checked = {}
    user_map = checked.get(user) if isinstance(checked.get(user), dict) else {}
    global_map = checked.get("_global") if isinstance(checked.get("_global"), dict) else {}

    steps_out = []
    total_tasks = 0
    done_tasks = 0
    for step in GUIDE_STEPS:
        tasks_out = []
        step_done = 0
        for t in step["tasks"]:
            total_tasks += 1
            tid = f"{step['id']}.{t['id']}"
            auto = _auto_done(t.get("auto"), counts)
            manual = bool(user_map.get(tid) or global_map.get(tid))
            done = auto or manual
            if done:
                done_tasks += 1
                step_done += 1
            tasks_out.append(
                {
                    **t,
                    "task_key": tid,
                    "done": done,
                    "auto_done": auto,
                    "manual_done": manual,
                }
            )
        ratio = step_done / max(1, len(tasks_out))
        steps_out.append(
            {
                "id": step["id"],
                "title": step["title"],
                "blurb": step["blurb"],
                "tasks": tasks_out,
                "done_count": step_done,
                "task_count": len(tasks_out),
                "complete": step_done >= len(tasks_out),
                "progress": round(ratio, 2),
            }
        )

    # 当前建议步骤：第一个未完成
    current = steps_out[0]["id"]
    for s in steps_out:
        if not s["complete"]:
            current = s["id"]
            break
    else:
        current = steps_out[-1]["id"]

    return {
        "ok": True,
        "title": "新手入门",
        "thesis": "精髓顺序：建档案 → 录期初 → 做业务 → 看报表。先主数据，再流水，最后报表。",
        "iron_rules": [
            "销售开单不出库；采购开单不收货",
            "库存变动只能仓库过账",
            "草稿不过账不进库存/应收；过账才算数",
        ],
        "steps": steps_out,
        "current_step": current,
        "progress": {
            "done": done_tasks,
            "total": total_tasks,
            "pct": round(100.0 * done_tasks / max(1, total_tasks)),
        },
        "counts": {k: v for k, v in counts.items() if k != "overview"},
        "user": user,
    }


def mark_task(store: ErpStore, task_key: str, *, done: bool = True, user: str = "") -> dict[str, Any]:
    key = str(task_key or "").strip()
    if not key or "." not in key:
        raise ValueError("无效任务")
    raw = store.get_setting(SETTING_KEY, {}) or {}
    if not isinstance(raw, dict):
        raw = {}
    u = str(user or "").strip() or "_global"
    bucket = dict(raw.get(u) if isinstance(raw.get(u), dict) else {})
    if done:
        bucket[key] = True
    else:
        bucket.pop(key, None)
    raw = dict(raw)
    raw[u] = bucket
    store.set_setting(SETTING_KEY, raw)
    return build_guide(store, user=user)
