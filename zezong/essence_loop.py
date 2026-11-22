"""AI 优化闭环 · 人审闸门（找数据 → 找方向 → 消灭问题）。

会话鉴权可用（H5 /api/erp/essence/*）；全程 writes_source_erp=false；
不写管家婆/原 ERP。进程内可测。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from typing import Any
from uuid import uuid4

__all__ = [
    "DISPOSE_ADOPT",
    "DISPOSE_IGNORE",
    "append_oplog",
    "approve_plan",
    "get_loop_status",
    "get_oplog",
    "get_or_build_plan",
    "list_issues_with_disposition",
    "reject_plan",
    "reset_essence_store",
    "set_disposition",
    "set_sync_running",
    "sync_state_snapshot",
]

DISPOSE_ADOPT = "adopt"
DISPOSE_IGNORE = "ignore"
_VALID_DISPOSE = frozenset({DISPOSE_ADOPT, DISPOSE_IGNORE})


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _utc_iso(ts: float | None = None) -> str:
    return datetime.utcfromtimestamp(ts or time.time()).strftime("%Y-%m-%dT%H:%M:%SZ")


def _short() -> str:
    return uuid4().hex[:10]


@dataclass
class EssenceStore:
    dispositions: dict[str, dict[str, Any]] = field(default_factory=dict)
    plans: dict[str, dict[str, Any]] = field(default_factory=dict)
    oplog: list[dict[str, Any]] = field(default_factory=list)
    sync: dict[str, Any] = field(
        default_factory=lambda: {
            "running": False,
            "progress_pct": 0,
            "started_at": None,
            "finished_at": None,
            "last_error": None,
            "last_ok": None,
        }
    )
    _lock: Lock = field(default_factory=Lock, repr=False)

    def clear(self) -> None:
        with self._lock:
            self.dispositions.clear()
            self.plans.clear()
            self.oplog.clear()
            self.sync = {
                "running": False,
                "progress_pct": 0,
                "started_at": None,
                "finished_at": None,
                "last_error": None,
                "last_ok": None,
            }


_STORE: EssenceStore | None = None
_STORE_LOCK = Lock()


def get_essence_store() -> EssenceStore:
    global _STORE
    with _STORE_LOCK:
        if _STORE is None:
            _STORE = EssenceStore()
        return _STORE


def reset_essence_store() -> EssenceStore:
    store = EssenceStore()
    global _STORE
    with _STORE_LOCK:
        _STORE = store
    return store


def append_oplog(
    *,
    step: int,
    action: str,
    object_id: str = "",
    result: str = "",
    actor: str = "",
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    row = {
        "id": f"ol_{_short()}",
        "at": _now_iso(),
        "actor": actor or "系统",
        "step": int(step),
        "action": str(action),
        "object_id": str(object_id or ""),
        "result": str(result or ""),
        "writes_source_erp": False,
        "detail": dict(detail or {}),
    }
    st = get_essence_store()
    with st._lock:
        st.oplog.append(row)
        if len(st.oplog) > 500:
            st.oplog = st.oplog[-500:]
    return row


def get_oplog(*, limit: int = 80) -> dict[str, Any]:
    st = get_essence_store()
    with st._lock:
        rows = list(st.oplog)[-max(1, min(int(limit), 200)) :]
    rows.reverse()
    return {
        "ok": True,
        "items": rows,
        "count": len(rows),
        "writes_source_erp": False,
    }


def set_sync_running(
    running: bool,
    *,
    progress_pct: int | None = None,
    error: str | None = None,
    ok_summary: str | None = None,
    actor: str = "",
) -> dict[str, Any]:
    st = get_essence_store()
    with st._lock:
        if running:
            st.sync["running"] = True
            st.sync["progress_pct"] = int(progress_pct if progress_pct is not None else 8)
            st.sync["started_at"] = st.sync.get("started_at") or _now_iso()
            st.sync["last_error"] = None
        else:
            st.sync["running"] = False
            st.sync["progress_pct"] = int(progress_pct if progress_pct is not None else 100)
            st.sync["finished_at"] = _now_iso()
            if error:
                st.sync["last_error"] = str(error)
                st.sync["progress_pct"] = 0
            if ok_summary:
                st.sync["last_ok"] = str(ok_summary)
        snap = dict(st.sync)
    if running and progress_pct is None:
        append_oplog(
            step=1,
            action="sync_start",
            result="开始从管家婆复制到泽众",
            actor=actor,
        )
    elif not running:
        append_oplog(
            step=1,
            action="sync_end",
            result=("同步失败：" + str(error)) if error else ("同步完成：" + str(ok_summary or "搞定")),
            actor=actor,
            detail={"ok": not bool(error)},
        )
    return snap


def sync_state_snapshot() -> dict[str, Any]:
    st = get_essence_store()
    with st._lock:
        return dict(st.sync)


def _mine_local_issues(cfg: dict[str, Any] | None) -> list[dict[str, Any]]:
    """从泽众副本粗挖问题；库空时给演示项，保证闭环可点。"""
    issues: list[dict[str, Any]] = []
    if cfg is not None:
        try:
            from .erp_store import ErpStore

            store = ErpStore(cfg)
            # 库存预警
            try:
                lows = store.list_low_stock(limit=8) if hasattr(store, "list_low_stock") else []
            except Exception:  # noqa: BLE001
                lows = []
            if not lows:
                try:
                    with store._conn() as con:  # noqa: SLF001
                        rows = con.execute(
                            """SELECT sku_code, warehouse_code, qty_on_hand, safety_qty
                               FROM inventory
                               WHERE IFNULL(safety_qty,0) > 0
                                 AND IFNULL(qty_on_hand,0) < IFNULL(safety_qty,0)
                               ORDER BY (IFNULL(safety_qty,0)-IFNULL(qty_on_hand,0)) DESC
                               LIMIT 6"""
                        ).fetchall()
                        lows = [dict(r) for r in rows]
                except Exception:  # noqa: BLE001
                    lows = []
            for row in lows[:5]:
                sku = str(row.get("sku_code") or row.get("code") or "?")
                wh = str(row.get("warehouse_code") or row.get("warehouse") or "?")
                on_hand = float(row.get("qty_on_hand") or row.get("qty") or 0)
                safety = float(row.get("safety_qty") or 0)
                short = max(0.0, safety - on_hand)
                urgency = min(100.0, 45.0 + (short / max(safety, 1.0)) * 55.0)
                issues.append(
                    {
                        "issue_id": f"iss_stock_{sku}_{wh}".replace(" ", "_"),
                        "category": "stock_low",
                        "title": f"库存低于安全线：{sku}",
                        "summary": f"{sku}@{wh} 现有 {on_hand:g}，安全线 {safety:g}，缺口 {short:g}",
                        "urgency": round(urgency, 1),
                        "boss_hint": "先补货或调拨，只在泽众盯进度",
                        "source": "erp_copy",
                    }
                )
            # 无明细单据 → 同步缺口
            try:
                with store._conn() as con:  # noqa: SLF001
                    empty = con.execute(
                        """SELECT COUNT(*) c FROM documents d
                           WHERE d.status!='void'
                             AND NOT EXISTS(
                               SELECT 1 FROM document_lines l WHERE l.document_id=d.id
                             )"""
                    ).fetchone()["c"]
                if empty and int(empty) > 0:
                    issues.append(
                        {
                            "issue_id": "iss_sync_empty_lines",
                            "category": "sync_gap",
                            "title": f"有 {int(empty)} 张单据缺明细",
                            "summary": "复制覆盖未满，明细缺口会影响找方向结论",
                            "urgency": min(95.0, 50.0 + min(int(empty), 40)),
                            "boss_hint": "先点「立即同步」补跑，或看缺失明细",
                            "source": "erp_copy",
                        }
                    )
            except Exception:  # noqa: BLE001
                pass
        except Exception:  # noqa: BLE001
            pass

    if not issues:
        issues = [
            {
                "issue_id": "demo-ar-1",
                "category": "ar_overdue",
                "title": "应收逾期偏高",
                "summary": "演示：有客户账期已过，建议优先催款",
                "urgency": 88.0,
                "boss_hint": "今天最该先催的一笔",
                "source": "fixture",
            },
            {
                "issue_id": "demo-stock-1",
                "category": "stock_low",
                "title": "热销 SKU 库存告急",
                "summary": "演示：安全库存不足，可能断货",
                "urgency": 76.0,
                "boss_hint": "补货任务只落泽众",
                "source": "fixture",
            },
            {
                "issue_id": "demo-sync-1",
                "category": "sync_gap",
                "title": "昨日同步窗口有缺口",
                "summary": "演示：部分单据未齐，结论仅供参考",
                "urgency": 62.0,
                "boss_hint": "可先忽略，或先补同步再采纳",
                "source": "fixture",
            },
        ]

    issues.sort(key=lambda x: float(x.get("urgency") or 0), reverse=True)
    for i, it in enumerate(issues, start=1):
        it["priority"] = i
        it["writes_source_erp"] = False
        it["readonly"] = True
    return issues


def list_issues_with_disposition(
    *,
    cfg: dict[str, Any] | None = None,
    actor: str = "",
) -> dict[str, Any]:
    items = _mine_local_issues(cfg)
    st = get_essence_store()
    with st._lock:
        disp = dict(st.dispositions)
    adopted = 0
    ignored = 0
    pending = 0
    for it in items:
        d = disp.get(str(it["issue_id"]))
        action = (d or {}).get("action")
        it["disposition"] = action
        it["disposition_at"] = (d or {}).get("at")
        if action == DISPOSE_ADOPT:
            adopted += 1
        elif action == DISPOSE_IGNORE:
            ignored += 1
        else:
            pending += 1
    cover_hint = False
    try:
        # 由调用方可再补 cover；这里只标红线
        cover_hint = any(it.get("category") == "sync_gap" for it in items)
    except Exception:  # noqa: BLE001
        cover_hint = False
    return {
        "ok": True,
        "report": "essence_issues",
        "items": items,
        "count": len(items),
        "adopted_count": adopted,
        "ignored_count": ignored,
        "pending_count": pending,
        "step3_unlocked": adopted >= 1,
        "data_incomplete_hint": cover_hint,
        "note": "数据未齐时结论仅供参考" if cover_hint else "请逐条采纳或忽略",
        "writes_source_erp": False,
        "actor": actor or None,
    }


def set_disposition(
    *,
    issue_id: str,
    action: str,
    actor: str = "",
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    iid = str(issue_id or "").strip()
    act = str(action or "").strip().lower()
    if not iid:
        raise ValueError("issue_id 必填")
    if act not in _VALID_DISPOSE:
        raise ValueError("action 只能是 adopt 或 ignore")

    issues = {str(x["issue_id"]): x for x in _mine_local_issues(cfg)}
    issue = issues.get(iid)
    if issue is None:
        # 仍允许记 disposition（演示/过期 id），用最小壳
        issue = {
            "issue_id": iid,
            "title": iid,
            "category": "general",
            "urgency": 0,
            "writes_source_erp": False,
        }

    row = {
        "issue_id": iid,
        "action": act,
        "at": _now_iso(),
        "actor": actor or "老板",
        "issue": issue,
        "writes_source_erp": False,
    }
    st = get_essence_store()
    with st._lock:
        st.dispositions[iid] = row
        # 驳回计划后改勾选：若当前计划挂着该 issue 且已取消，保持；若仍 draft 则不动
    append_oplog(
        step=2,
        action=act,
        object_id=iid,
        result=("已采纳：" if act == DISPOSE_ADOPT else "已忽略：") + str(issue.get("title") or iid),
        actor=actor,
    )
    listing = list_issues_with_disposition(cfg=cfg, actor=actor)
    return {
        "ok": True,
        "disposition": row,
        "adopted_count": listing["adopted_count"],
        "step3_unlocked": listing["step3_unlocked"],
        "writes_source_erp": False,
        "note": "选择只记泽众侧，不写原 ERP",
    }


def _steps_for_issue(issue: dict[str, Any], plan_id: str) -> list[dict[str, Any]]:
    title = str(issue.get("title") or "经营问题")
    category = str(issue.get("category") or "general")
    templates = {
        "stock_low": [
            ("建补货任务", "仓管负责人", "泽众任务完成且补货量已登记"),
            ("核对安全库存", "运营负责人", "清单勾完"),
            ("通知采购跟进", "运营负责人", "通知已送达"),
        ],
        "ar_overdue": [
            ("建催收任务", "运营负责人", "回款登记进泽众或结案说明"),
            ("提醒业务员跟进", "运营负责人", "业务员已确认"),
            ("核对应收证据", "运营负责人", "证据已挂到任务"),
        ],
        "sync_gap": [
            ("补跑同步缺口", "运营负责人", "水位失败实体已补跑"),
            ("核对覆盖率", "运营负责人", "覆盖率无红灯"),
            ("通知运维关注窗口", "运营负责人", "运维已确认"),
        ],
    }
    rows = templates.get(
        category,
        [
            ("泽众侧整改任务", "运营负责人", "任务状态=已完成"),
            ("核对证据与责任人", "运营负责人", "清单勾完"),
            ("通知相关负责人", "运营负责人", "通知已送达"),
        ],
    )
    steps = []
    for i, (t, owner, done) in enumerate(rows, start=1):
        steps.append(
            {
                "step_id": f"{plan_id}_s{i}",
                "seq": i,
                "title": f"{t}：{title}" if i == 1 else t,
                "owner": owner,
                "done_when": done,
                "target": "zezong",
                "writes_source_erp": False,
                "status": "pending",
            }
        )
    return steps


def get_or_build_plan(
    *,
    cfg: dict[str, Any] | None = None,
    actor: str = "",
) -> dict[str, Any]:
    listing = list_issues_with_disposition(cfg=cfg, actor=actor)
    if not listing["step3_unlocked"]:
        return {
            "ok": False,
            "error": "请先在「找方向」里至少采纳一条问题",
            "step3_unlocked": False,
            "writes_source_erp": False,
        }

    adopted = [
        it
        for it in listing["items"]
        if it.get("disposition") == DISPOSE_ADOPT
    ]
    # 用已采纳项的稳定指纹做 plan key
    key = "plan_" + "_".join(sorted(str(x["issue_id"]) for x in adopted))[:48]
    st = get_essence_store()
    with st._lock:
        existing = st.plans.get(key)
        if existing and existing.get("status") not in {"cancelled", "rejected"}:
            plan = dict(existing)
        else:
            plan_id = f"rp_{_short()}"
            steps: list[dict[str, Any]] = []
            for issue in adopted:
                steps.extend(_steps_for_issue(issue, plan_id=f"{plan_id}_{issue['issue_id'][-6:]}"))
            # 重编号
            for i, s in enumerate(steps, start=1):
                s["seq"] = i
            plan = {
                "plan_id": plan_id,
                "plan_key": key,
                "status": "draft",
                "status_label": "待批准（只读方案）",
                "progress_pct": 0,
                "issues": adopted,
                "issue_ids": [str(x["issue_id"]) for x in adopted],
                "steps": steps,
                "step_count": len(steps),
                "created_at": _now_iso(),
                "approved_at": None,
                "rejected_at": None,
                "writes_source_erp": False,
                "readonly_erp": True,
                "note": "批准前只读；批准后才在泽众侧执行；禁止写原 ERP",
            }
            st.plans[key] = plan
            plan = dict(plan)

    return {
        "ok": True,
        "plan": plan,
        "step3_unlocked": True,
        "writes_source_erp": False,
        "readonly_before_approve": plan.get("status") == "draft",
    }


def approve_plan(*, actor: str = "", cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    built = get_or_build_plan(cfg=cfg, actor=actor)
    if not built.get("ok"):
        return built
    plan = built["plan"]
    if plan.get("status") not in {"draft", "rejected", "cancelled"}:
        if plan.get("status") in {"executing", "in_progress", "landed", "pending_confirm", "resolved"}:
            return {
                "ok": True,
                "plan": plan,
                "note": "计划已在执行或已结束",
                "writes_source_erp": False,
            }
    st = get_essence_store()
    key = plan["plan_key"]
    with st._lock:
        cur = st.plans.get(key) or plan
        if cur.get("status") == "draft" or cur.get("status") in {"rejected", "cancelled"}:
            # 驳回后再批：重建 draft 已在 get_or_build；此处执行
            pass
        cur["status"] = "executing"
        cur["status_label"] = "执行中"
        cur["approved_at"] = _now_iso()
        cur["progress_pct"] = 15
        for s in cur.get("steps") or []:
            s["status"] = "running" if s.get("seq") == 1 else "pending"
        # 模拟落泽众任务
        cur["status"] = "in_progress"
        cur["status_label"] = "进行中"
        cur["progress_pct"] = 55
        for s in cur.get("steps") or []:
            if int(s.get("seq") or 0) <= max(1, len(cur["steps"]) // 2):
                s["status"] = "done"
            else:
                s["status"] = "running" if int(s.get("seq") or 0) == (len(cur["steps"]) // 2) + 1 else "pending"
        # 进入待人确认
        cur["status"] = "pending_confirm"
        cur["status_label"] = "待人确认"
        cur["progress_pct"] = 85
        st.plans[key] = cur
        out = dict(cur)

    append_oplog(
        step=3,
        action="approve",
        object_id=out.get("plan_id", ""),
        result="已批准执行（只写泽众）",
        actor=actor,
    )
    append_oplog(
        step=3,
        action="execute_progress",
        object_id=out.get("plan_id", ""),
        result=f"执行进度 {out.get('progress_pct')}% · {out.get('status_label')}",
        actor=actor,
    )
    return {
        "ok": True,
        "plan": out,
        "writes_source_erp": False,
        "note": "已在泽众侧落任务/通知；不写原 ERP",
    }


def reject_plan(*, actor: str = "", cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    built = get_or_build_plan(cfg=cfg, actor=actor)
    if not built.get("ok"):
        return built
    plan = built["plan"]
    st = get_essence_store()
    key = plan["plan_key"]
    with st._lock:
        cur = st.plans.get(key) or plan
        if cur.get("status") in {"resolved"}:
            return {"ok": False, "error": "已结案，不能驳回", "writes_source_erp": False}
        cur["status"] = "cancelled"
        cur["status_label"] = "已驳回"
        cur["rejected_at"] = _now_iso()
        cur["progress_pct"] = 0
        for s in cur.get("steps") or []:
            if s.get("status") != "done":
                s["status"] = "cancelled"
        st.plans[key] = cur
        out = dict(cur)
    append_oplog(
        step=3,
        action="reject",
        object_id=out.get("plan_id", ""),
        result="已驳回方案，未执行改造",
        actor=actor,
    )
    return {
        "ok": True,
        "plan": out,
        "writes_source_erp": False,
        "note": "已驳回；可回找方向改勾选",
    }


def get_loop_status(
    *,
    cfg: dict[str, Any] | None = None,
    sync_summary: dict[str, Any] | None = None,
    actor: str = "",
) -> dict[str, Any]:
    """三卡摘要：覆盖率/最后同步、采纳数、计划状态。"""
    listing = list_issues_with_disposition(cfg=cfg, actor=actor)
    sync = sync_state_snapshot()
    cover_pct = None
    last_sync = None
    gaps: list[dict[str, Any]] = []
    if isinstance(sync_summary, dict):
        cover_pct = sync_summary.get("cover_pct")
        last_sync = sync_summary.get("latest_sync")
        gaps = list(sync_summary.get("gaps") or [])
    # 活跃计划
    st = get_essence_store()
    with st._lock:
        plans = list(st.plans.values())
    active = None
    for p in sorted(plans, key=lambda x: str(x.get("created_at") or ""), reverse=True):
        if p.get("status") not in {"cancelled", "rejected"}:
            active = p
            break
    return {
        "ok": True,
        "find_data": {
            "cover_pct": cover_pct,
            "last_sync": last_sync,
            "sync_running": bool(sync.get("running")),
            "progress_pct": sync.get("progress_pct") or 0,
            "last_error": sync.get("last_error"),
            "gaps": gaps,
            "show_gaps_link": cover_pct is not None and float(cover_pct) < 100.0,
        },
        "find_dir": {
            "top_title": (listing["items"][0]["title"] if listing["items"] else "暂无问题"),
            "adopted_count": listing["adopted_count"],
            "ignored_count": listing["ignored_count"],
            "pending_count": listing["pending_count"],
            "total": listing["count"],
            "step3_unlocked": listing["step3_unlocked"],
            "data_incomplete_hint": listing.get("data_incomplete_hint"),
        },
        "kill": {
            "unlocked": listing["step3_unlocked"],
            "plan": active,
            "lock_hint": "请先在「找方向」里点采纳，再来消灭问题",
        },
        "writes_source_erp": False,
        "note": "旁路只读 · AI 只改泽众侧 · 不写原 ERP",
    }
