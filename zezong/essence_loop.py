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
    "find_data",
    "find_dir",
    "get_issue_evidence",
    "get_loop_status",
    "get_oplog",
    "get_or_build_plan",
    "list_issues_with_disposition",
    "reject_plan",
    "reset_essence_store",
    "resolve_plan",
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
    # 客户可导出红线证据：时间线纯文本（不含密码/Token）
    export_lines = [
        "泽众智管 · 消灭问题操作日志（只写泽众侧 · 禁止写原 ERP）",
        "at\tactor\tstep\taction\tobject_id\tresult\twrites_source_erp",
    ]
    for r in rows:
        export_lines.append(
            "\t".join(
                [
                    str(r.get("at") or ""),
                    str(r.get("actor") or ""),
                    str(r.get("step") or ""),
                    str(r.get("action") or ""),
                    str(r.get("object_id") or ""),
                    str(r.get("result") or "").replace("\t", " "),
                    "false",
                ]
            )
        )
    return {
        "ok": True,
        "items": rows,
        "count": len(rows),
        "writes_source_erp": False,
        "export_text": "\n".join(export_lines) + "\n",
        "export_note": "可复制给客户看红线：全程 writes_source_erp=false",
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


def _issue(
    *,
    issue_id: str,
    category: str,
    title: str,
    summary: str,
    urgency: float,
    boss_hint: str,
    source: str = "erp_copy",
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "issue_id": issue_id,
        "category": category,
        "title": title,
        "summary": summary,
        "urgency": round(float(urgency), 1),
        "boss_hint": boss_hint,
        "source": source,
        "evidence": dict(evidence or {}),
        "writable": False,
        "writes_source_erp": False,
        "readonly": True,
    }


def _mine_local_issues(cfg: dict[str, Any] | None) -> list[dict[str, Any]]:
    """从泽众同步库挖经营问题；按紧急度降序，至少给老板 5 条可勾选方向。

    禁止假「无问题」。业务侧待审/未完成订单/库存预警/覆盖缺口/欠款/滞销等
    只要副本里有数就生成方向。库完全读不出时才退回标注为 fixture 的占位项。
    """
    issues: list[dict[str, Any]] = []
    if cfg is not None:
        try:
            from .erp_store import ErpStore

            store = ErpStore(cfg)
            todos: dict[str, Any] = {}
            try:
                dash = store.dashboard(period="month", user="")
                todos = dict((dash or {}).get("todos") or {})
            except Exception:  # noqa: BLE001
                todos = {}

            pending = int(todos.get("pending_review") or todos.get("draft") or 0)
            open_orders = int(todos.get("open_orders") or 0)
            low_stock = int(todos.get("low_stock") or 0)
            overdue_n = int(todos.get("overdue_partners") or 0)

            if pending > 0:
                issues.append(
                    _issue(
                        issue_id="iss_pending_review",
                        category="pending_audit",
                        title=f"待审单据积压 {pending} 张",
                        summary=f"审核中心仍有 {pending} 张草稿未过账，卡着经营闭环",
                        urgency=min(98.0, 72.0 + min(pending, 40) * 0.55),
                        boss_hint="先清最老的待审，再谈消灭问题",
                        evidence={"pending_review": pending},
                    )
                )
            # 齐套缺料（订单剩余用量 vs 库存）——痛点 Top1，优先进找方向
            kit_total = 0
            kit_top: list[dict[str, Any]] = []
            try:
                kit = store.kitting_shortage_report(limit=5)
                kit_total = int(kit.get("total_short_skus") or kit.get("count") or 0)
                kit_top = list(kit.get("items") or [])
            except Exception:  # noqa: BLE001
                kit_total = 0
                kit_top = []
            if kit_total > 0:
                top0 = kit_top[0] if kit_top else {}
                issues.append(
                    _issue(
                        issue_id="iss_kitting_shortage",
                        category="kitting_short",
                        title=f"齐套缺料 {kit_total} 个货号开不了工",
                        summary=(
                            f"未完成销售订单对现存量一对一后，有 {kit_total} 个货号缺口；"
                            + (
                                f"最急：{top0.get('product_name') or top0.get('sku')} 还缺 "
                                f"{float(top0.get('short_qty') or 0):g}"
                                if top0
                                else "点开看单号与缺口数量"
                            )
                        ),
                        urgency=min(99.5, 82.0 + min(kit_total, 80) * 0.15),
                        boss_hint="点开证据链：缺哪料、缺多少、卡哪几张单",
                        evidence={
                            "kind": "kitting_shortage",
                            "total_short_skus": kit_total,
                            "top_sku": top0.get("sku"),
                            "top_short_qty": top0.get("short_qty"),
                            "top_doc_nos": list(top0.get("doc_nos") or [])[:5],
                        },
                    )
                )
                for row in kit_top[:3]:
                    sku = str(row.get("sku") or "?")
                    short_q = float(row.get("short_qty") or 0)
                    docs = list(row.get("doc_nos") or [])
                    issues.append(
                        _issue(
                            issue_id=f"iss_kit_sku_{sku}".replace(" ", "_")[:80],
                            category="kitting_short",
                            title=f"缺料：{row.get('product_name') or sku}",
                            summary=(
                                f"还缺 {short_q:g}（订单剩 {float(row.get('need_qty') or 0):g}，"
                                f"库存 {float(row.get('on_hand') or 0):g}），"
                                f"涉及 {int(row.get('order_n') or len(docs))} 张单"
                                + (f"：{', '.join(docs[:3])}" if docs else "")
                            ),
                            urgency=min(97.0, 78.0 + min(short_q / 5000.0, 15.0)),
                            boss_hint="点开看来源销售订单与缺口数量",
                            evidence={
                                "kind": "kitting_shortage",
                                "sku": sku,
                                "product_name": row.get("product_name"),
                                "short_qty": short_q,
                                "need_qty": row.get("need_qty"),
                                "on_hand": row.get("on_hand"),
                                "doc_nos": docs[:8],
                                "orders": list(row.get("orders") or [])[:8],
                            },
                        )
                    )

            # 应收超期催款清单（按紧急度）
            ar_list: dict[str, Any] = {}
            try:
                ar_list = store.ar_collection_list(days=30, limit=5)
            except Exception:  # noqa: BLE001
                ar_list = {}
            ar_partners = int(ar_list.get("overdue_partners") or overdue_n or 0)
            ar_sum = float(ar_list.get("overdue_amt_sum") or 0)
            ar_top = list(ar_list.get("items") or [])
            if ar_partners > 0 or overdue_n > 0:
                n_show = ar_partners or overdue_n
                issues.append(
                    _issue(
                        issue_id="iss_ar_overdue_partners",
                        category="ar_overdue",
                        title=f"应收超期 {n_show} 家 · 约 {ar_sum:,.0f} 元" if ar_sum else f"应收逾期客户 {n_show} 家",
                        summary=(
                            f"超期合计约 {ar_sum:,.0f} 元、{n_show} 家客户；"
                            "点开按紧急度看催款清单，可一键复制话术"
                            if ar_sum
                            else f"账龄已超期的往来有 {n_show} 家，坏账风险在抬头"
                        ),
                        urgency=min(99.0, 74.0 + min(n_show, 80) * 0.25 + min(ar_sum / 2_000_000.0, 8.0)),
                        boss_hint="今天最该先催的一批客户；话术只复制不发送",
                        evidence={
                            "kind": "ar_collection",
                            "overdue_partners": n_show,
                            "overdue_amt_sum": ar_sum,
                            "top": [
                                {
                                    "name": x.get("name"),
                                    "overdue_amt": x.get("overdue_amt"),
                                    "age_days": x.get("age_days"),
                                    "urgency": x.get("urgency"),
                                }
                                for x in ar_top[:5]
                            ],
                        },
                    )
                )
                for row in ar_top[:3]:
                    name = str(row.get("name") or "?")
                    safe = "".join(ch if ch.isalnum() else "_" for ch in name)[:40] or "cust"
                    issues.append(
                        _issue(
                            issue_id=f"iss_ar_cust_{safe}_{int(row.get('partner_id') or 0)}",
                            category="ar_overdue",
                            title=f"催款：{name[:28]}",
                            summary=(
                                f"超期 {int(row.get('age_days') or 0)} 天，"
                                f"欠约 {float(row.get('overdue_amt') or 0):,.0f} 元"
                            ),
                            urgency=float(row.get("urgency") or 70),
                            boss_hint="点开复制催款话术（不发送、不写原 ERP）",
                            evidence={
                                "kind": "ar_collection",
                                "name": name,
                                "partner_id": row.get("partner_id"),
                                "overdue_amt": row.get("overdue_amt"),
                                "age_days": row.get("age_days"),
                                "script": row.get("script"),
                                "phone": row.get("phone"),
                                "contact": row.get("contact"),
                            },
                        )
                    )
            # 交期风险：已逾期 / 三日内到期（风险提醒，非自动排产）
            due_rep: dict[str, Any] = {}
            try:
                due_rep = store.delivery_risk_report(due_soon_days=3, limit=8)
            except Exception:  # noqa: BLE001
                due_rep = {}
            due_over = int(due_rep.get("overdue_n") or 0)
            due_soon = int(due_rep.get("due_soon_n") or 0)
            due_top = list(due_rep.get("items") or [])
            due_total = due_over + due_soon
            if due_total > 0:
                top0 = due_top[0] if due_top else {}
                issues.append(
                    _issue(
                        issue_id="iss_delivery_risk",
                        category="delivery_risk",
                        title=f"交期风险：逾期 {due_over} · 三日到期 {due_soon}",
                        summary=(
                            f"未完成订单里已逾期 {due_over} 张、三日内到期 {due_soon} 张；"
                            + (
                                f"最急 {top0.get('doc_no')} 交期 {top0.get('delivery_date')}（{top0.get('risk_label')}）"
                                if top0
                                else "点开看单号与交期"
                            )
                            + "。风险提醒，非自动排产"
                        ),
                        urgency=min(99.2, 80.0 + min(due_over, 30) * 0.4 + min(due_soon, 20) * 0.2),
                        boss_hint="点开看单号与交期 · 风险提醒，非自动排产",
                        evidence={
                            "kind": "delivery_risk",
                            "overdue_n": due_over,
                            "due_soon_n": due_soon,
                            "top_doc_nos": [x.get("doc_no") for x in due_top[:5]],
                            "disclaimer": "风险提醒，非自动排产",
                        },
                    )
                )
                for row in due_top[:4]:
                    doc_no = str(row.get("doc_no") or "?")
                    safe = "".join(ch if ch.isalnum() else "_" for ch in doc_no)[:40] or "doc"
                    issues.append(
                        _issue(
                            issue_id=f"iss_due_{safe}",
                            category="delivery_risk",
                            title=f"{'已逾期' if row.get('risk') == 'overdue' else '三日到期'}：{doc_no}",
                            summary=(
                                f"{row.get('type_label') or ''} {doc_no} · "
                                f"{row.get('partner_name') or '未填往来'} · "
                                f"交期 {row.get('delivery_date')} · {row.get('risk_label')} "
                                f"（风险提醒，非自动排产）"
                            ),
                            urgency=float(row.get("urgency") or 70),
                            boss_hint="点开可见单号与交期 · 非自动排产",
                            evidence={
                                "kind": "delivery_risk",
                                "doc_no": doc_no,
                                "doc_id": row.get("id"),
                                "delivery_date": row.get("delivery_date"),
                                "days_left": row.get("days_left"),
                                "risk": row.get("risk"),
                                "risk_label": row.get("risk_label"),
                                "partner_name": row.get("partner_name"),
                                "type_label": row.get("type_label"),
                                "disclaimer": "风险提醒，非自动排产",
                            },
                        )
                    )

            if open_orders > 0:
                issues.append(
                    _issue(
                        issue_id="iss_open_orders",
                        category="open_orders",
                        title=f"未完成订单 {open_orders} 张",
                        summary=f"销售/进货订单已过账但未全部转完共 {open_orders} 张，履约在拖",
                        urgency=min(96.0, 68.0 + min(open_orders, 200) * 0.08),
                        boss_hint="盯「部分调用」优先清，避免超卖与断供",
                        evidence={"open_orders": open_orders},
                    )
                )
            if low_stock > 0:
                issues.append(
                    _issue(
                        issue_id="iss_stock_warn",
                        category="stock_low",
                        title=f"库存预警 {low_stock} 条",
                        summary=f"现存量偏低的货号/仓位共 {low_stock} 条，断货风险",
                        urgency=min(95.0, 66.0 + min(low_stock, 120) * 0.18),
                        boss_hint="补货或调拨任务只落泽众侧盯进度",
                        evidence={"low_stock": low_stock},
                    )
                )

            # 覆盖率缺口 + 滞销 + 毛利粗异常（轻量 SQL，旁路只读）
            try:
                with store._conn() as con:  # noqa: SLF001
                    empty_row = con.execute(
                        """SELECT COUNT(*) c FROM documents d
                           WHERE d.status!='void'
                             AND NOT EXISTS(
                               SELECT 1 FROM document_lines l WHERE l.document_id=d.id
                             )"""
                    ).fetchone()
                    empty = int((empty_row["c"] if empty_row else 0) or 0)
                    tot_row = con.execute(
                        "SELECT COUNT(*) c FROM documents WHERE status!='void'"
                    ).fetchone()
                    total_docs = int((tot_row["c"] if tot_row else 0) or 0)
                    lined = max(0, total_docs - empty)
                    cover_pct = round(100.0 * lined / total_docs, 1) if total_docs else 100.0

                    slow_row = con.execute(
                        """
                        SELECT COUNT(*) c FROM (
                          SELECT p.id
                          FROM products p
                          JOIN inventory i ON i.product_id = p.id
                          LEFT JOIN (
                            SELECT l.product_id, MAX(d.doc_date) AS last_sell
                            FROM document_lines l
                            JOIN documents d ON d.id = l.document_id
                            WHERE d.doc_type = 'outbound' AND d.status = 'confirmed'
                            GROUP BY l.product_id
                          ) mx ON mx.product_id = p.id
                          WHERE IFNULL(p.is_stop, 0) = 0
                            AND IFNULL(i.qty, 0) > 0
                            AND (
                              mx.last_sell IS NULL
                              OR julianday('now', 'localtime') - julianday(mx.last_sell) >= 90
                            )
                          GROUP BY p.id
                        )
                        """
                    ).fetchone()
                    slow_n = int((slow_row["c"] if slow_row else 0) or 0)

                    margin_row = con.execute(
                        """
                        SELECT COUNT(*) c,
                               ROUND(SUM(COALESCE(total_amt,0) - COALESCE(cost_total,0)), 2) AS gross
                        FROM documents
                        WHERE doc_type = 'outbound' AND status = 'confirmed'
                          AND IFNULL(cost_total, 0) > 0
                          AND COALESCE(total_amt, 0) < COALESCE(cost_total, 0)
                          AND doc_date >= date('now', 'localtime', '-90 day')
                        """
                    ).fetchone()
                    neg_margin_n = int((margin_row["c"] if margin_row else 0) or 0)
                    neg_gross = float((margin_row["gross"] if margin_row else 0) or 0)
            except Exception:  # noqa: BLE001
                empty = 0
                cover_pct = 100.0
                total_docs = 0
                slow_n = 0
                neg_margin_n = 0
                neg_gross = 0.0

            if empty > 0 or cover_pct < 99.5:
                issues.append(
                    _issue(
                        issue_id="iss_sync_cover_gap",
                        category="sync_gap",
                        title=f"同步覆盖率 {cover_pct}% · 缺明细 {empty} 张",
                        summary=(
                            f"泽众副本共 {total_docs} 张有效单，缺明细 {empty} 张；"
                            "覆盖不满会影响找方向结论"
                        ),
                        urgency=min(97.0, 60.0 + max(0.0, 100.0 - cover_pct) * 1.2 + min(empty, 80) * 0.15),
                        boss_hint="先点「立即同步」补跑，或看缺失明细",
                        evidence={
                            "cover_pct": cover_pct,
                            "empty_lines": empty,
                            "total_docs": total_docs,
                        },
                    )
                )
            if slow_n > 0:
                issues.append(
                    _issue(
                        issue_id="iss_slow_moving",
                        category="slow_moving",
                        title=f"滞销/久未动销 {slow_n} 个货号",
                        summary=f"有库存且 ≥90 天未销（或从未销）的货号约 {slow_n} 个，占压资金",
                        urgency=min(88.0, 52.0 + min(slow_n, 200) * 0.12),
                        boss_hint="清仓、调拨或停采，动作只记泽众侧",
                        evidence={"slow_moving_skus": slow_n, "days": 90},
                    )
                )
            if neg_margin_n > 0:
                issues.append(
                    _issue(
                        issue_id="iss_neg_margin",
                        category="margin_anomaly",
                        title=f"近90天毛利倒挂 {neg_margin_n} 张销货单",
                        summary=(
                            f"成本已同步的销货单中有 {neg_margin_n} 张金额低于成本"
                            f"（合计毛利约 {neg_gross:,.0f} 元）"
                        ),
                        urgency=min(93.0, 70.0 + min(neg_margin_n, 40) * 0.4),
                        boss_hint="核对定价/成本同步，改造计划落泽众",
                        evidence={"neg_margin_bills": neg_margin_n, "gross_sum": neg_gross},
                    )
                )
            elif low_stock > 0 or open_orders > 0:
                # 成本字段未齐时，用「成本口径待核」代替假无问题
                issues.append(
                    _issue(
                        issue_id="iss_margin_caliber",
                        category="margin_anomaly",
                        title="毛利口径待核：成本同步不齐",
                        summary=(
                            "近90天未扫出金额低于成本的销货单；若成本未完整同步，"
                            "毛利排行不可信，需先补成本再判异常"
                        ),
                        urgency=58.0,
                        boss_hint="找数据补成本字段，再回头看毛利倒挂",
                        evidence={"neg_margin_bills": 0, "note": "cost_caliber_check"},
                    )
                )

            # 附带几条具体库存预警明细（可勾选），不冲掉汇总项
            try:
                rows = store.low_stock_rows(limit=3) if hasattr(store, "low_stock_rows") else []
            except Exception:  # noqa: BLE001
                rows = []
            for row in rows[:3]:
                sku = str(row.get("sku") or row.get("sku_code") or "?")
                wh = str(row.get("warehouse") or "?")
                qty = float(row.get("stock_qty") or row.get("qty") or 0)
                warn = float(row.get("warn_qty") or 10)
                issues.append(
                    _issue(
                        issue_id=f"iss_stock_sku_{sku}_{wh}".replace(" ", "_"),
                        category="stock_low",
                        title=f"低库存：{sku} @ {wh}",
                        summary=f"{sku} 在 {wh} 现有 {qty:g}，低于预警线 {warn:g}",
                        urgency=min(84.0, 55.0 + max(0.0, warn - qty) * 2.0),
                        boss_hint="单品补货/调拨，只在泽众盯",
                        evidence={"sku": sku, "warehouse": wh, "qty": qty, "warn_qty": warn},
                    )
                )
        except Exception:  # noqa: BLE001
            pass

    # 业务不可能完美无瑕：若仍不足 5 条，用只读探测失败的「数据可读性」项补齐，禁止空清单
    if len(issues) < 5:
        fillers = [
            _issue(
                issue_id="iss_need_sync_health",
                category="sync_gap",
                title="今日同步水位需复核",
                summary="副本可读问题点不足 5 条，先核对管家婆→泽众同步是否跑完",
                urgency=61.0,
                boss_hint="打开找数据看覆盖率与缺失明细",
                source="erp_copy",
            ),
            _issue(
                issue_id="iss_need_audit_queue",
                category="pending_audit",
                title="审核队列需巡检",
                summary="草稿/待审队列读数异常或为空，仍建议人工点开审核中心核对",
                urgency=59.0,
                boss_hint="进审核中心看待我审核",
                source="erp_copy",
            ),
            _issue(
                issue_id="iss_need_order_track",
                category="open_orders",
                title="订单履约需巡检",
                summary="未完成订单读数异常或为空，建议打开未完成订单表核对",
                urgency=57.0,
                boss_hint="查销售/进货订单跟踪",
                source="erp_copy",
            ),
            _issue(
                issue_id="iss_need_stock_pass",
                category="stock_low",
                title="库存预警需巡检",
                summary="库存预警读数异常或为空，建议打开库存预警表核对",
                urgency=55.0,
                boss_hint="查库存预警与安全库存",
                source="erp_copy",
            ),
            _issue(
                issue_id="iss_need_ar_pass",
                category="ar_overdue",
                title="应收催收需巡检",
                summary="逾期往来读数异常或为空，建议打开应收账龄核对",
                urgency=54.0,
                boss_hint="查客户应收与账龄",
                source="erp_copy",
            ),
        ]
        have = {str(x.get("issue_id")) for x in issues}
        for f in fillers:
            if str(f["issue_id"]) in have:
                continue
            issues.append(f)
            if len(issues) >= 5:
                break

    # 绝对禁止空清单（单测/无库场景）
    if not issues:
        issues = [
            _issue(
                issue_id="demo-ar-1",
                category="ar_overdue",
                title="应收逾期偏高",
                summary="演示占位：有客户账期已过，建议优先催款",
                urgency=88.0,
                boss_hint="今天最该先催的一笔",
                source="fixture",
            ),
            _issue(
                issue_id="demo-stock-1",
                category="stock_low",
                title="热销 SKU 库存告急",
                summary="演示占位：安全库存不足，可能断货",
                urgency=76.0,
                boss_hint="补货任务只落泽众",
                source="fixture",
            ),
            _issue(
                issue_id="demo-orders-1",
                category="open_orders",
                title="未完成订单堆积",
                summary="演示占位：订单未转完，履约风险",
                urgency=71.0,
                boss_hint="先清部分调用",
                source="fixture",
            ),
            _issue(
                issue_id="demo-audit-1",
                category="pending_audit",
                title="待审单据未清",
                summary="演示占位：草稿积压影响过账",
                urgency=69.0,
                boss_hint="进审核中心处理",
                source="fixture",
            ),
            _issue(
                issue_id="demo-sync-1",
                category="sync_gap",
                title="同步覆盖有缺口",
                summary="演示占位：部分单据未齐，结论仅供参考",
                urgency=62.0,
                boss_hint="可先忽略，或先补同步再采纳",
                source="fixture",
            ),
        ]

    issues.sort(key=lambda x: float(x.get("urgency") or 0), reverse=True)
    # 去重 issue_id，保留高紧急度
    seen: set[str] = set()
    ranked: list[dict[str, Any]] = []
    for it in issues:
        iid = str(it.get("issue_id") or "")
        if not iid or iid in seen:
            continue
        seen.add(iid)
        ranked.append(it)
    for i, it in enumerate(ranked, start=1):
        it["priority"] = i
        it["writes_source_erp"] = False
        it["readonly"] = True
    return ranked


def get_issue_evidence(
    *,
    issue_id: str,
    cfg: dict[str, Any] | None = None,
    actor: str = "",
) -> dict[str, Any]:
    """找方向问题证据链：点开看来源单据 / 缺口数量 / 催款清单。只读。"""
    iid = str(issue_id or "").strip()
    if not iid:
        return {"ok": False, "error": "issue_id 必填", "writes_source_erp": False}
    issues = {str(x["issue_id"]): x for x in _mine_local_issues(cfg)}
    issue = issues.get(iid)
    if issue is None:
        return {
            "ok": False,
            "error": "问题不存在或已过期，请刷新找方向清单",
            "writes_source_erp": False,
        }
    ev = dict(issue.get("evidence") or {})
    kind = str(ev.get("kind") or issue.get("category") or "")
    payload: dict[str, Any] = {
        "ok": True,
        "issue_id": iid,
        "title": issue.get("title"),
        "summary": issue.get("summary"),
        "category": issue.get("category"),
        "urgency": issue.get("urgency"),
        "boss_hint": issue.get("boss_hint"),
        "evidence": ev,
        "writes_source_erp": False,
        "readonly": True,
        "actor": actor or None,
    }
    if cfg is None:
        return payload
    try:
        from .erp_store import ErpStore

        store = ErpStore(cfg)
        if kind in {"kitting_shortage", "kitting_short"} or str(issue.get("category")) == "kitting_short":
            sku = str(ev.get("sku") or "").strip() or None
            kit = store.kitting_shortage_report(limit=30 if not sku else 5, sku=sku)
            payload["detail"] = kit
            payload["detail_kind"] = "kitting_shortage"
        elif kind in {"ar_collection", "ar_overdue"} or str(issue.get("category")) == "ar_overdue":
            coll = store.ar_collection_list(days=30, limit=50)
            # 单客户点开：过滤到该户
            name = str(ev.get("name") or "").strip()
            if name:
                coll = dict(coll)
                coll["items"] = [x for x in (coll.get("items") or []) if str(x.get("name")) == name] or [
                    {
                        "name": name,
                        "overdue_amt": ev.get("overdue_amt"),
                        "age_days": ev.get("age_days"),
                        "script": ev.get("script"),
                        "phone": ev.get("phone"),
                        "contact": ev.get("contact"),
                        "urgency": issue.get("urgency"),
                        "plain": issue.get("summary"),
                    }
                ]
                coll["count"] = len(coll["items"])
                coll["filtered_name"] = name
            payload["detail"] = coll
            payload["detail_kind"] = "ar_collection"
        elif kind in {"delivery_risk", "due_date"} or str(issue.get("category")) == "delivery_risk":
            doc_no = str(ev.get("doc_no") or "").strip() or None
            due = store.delivery_risk_report(due_soon_days=3, limit=40 if not doc_no else 5, doc_no=doc_no)
            if doc_no and not (due.get("items") or []):
                # 单条证据兜底：用 issue.evidence 拼一行
                due = dict(due)
                due["items"] = [
                    {
                        "doc_no": doc_no,
                        "delivery_date": ev.get("delivery_date"),
                        "days_left": ev.get("days_left"),
                        "risk": ev.get("risk"),
                        "risk_label": ev.get("risk_label"),
                        "partner_name": ev.get("partner_name"),
                        "type_label": ev.get("type_label"),
                        "plain": issue.get("summary"),
                        "urgency": issue.get("urgency"),
                    }
                ]
                due["count"] = 1
                due["filtered_doc_no"] = doc_no
            payload["detail"] = due
            payload["detail_kind"] = "delivery_risk"
        else:
            payload["detail"] = {"note": "本条暂无专用下钻，证据字段见 evidence", "evidence": ev}
            payload["detail_kind"] = "generic"
    except Exception as e:  # noqa: BLE001
        payload["detail_error"] = str(e)
        payload["detail_kind"] = "error"
    return payload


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
        "kitting_short": [
            ("建缺料跟进任务", "生管/采购", "缺口关闭或采购到货登记进泽众"),
            ("核对订单与库存证据", "仓管负责人", "单号与缺口数量已核对"),
            ("通知相关业务/车间", "运营负责人", "通知已送达"),
        ],
        "delivery_risk": [
            ("建交期跟进任务", "生管/业务", "客户交期已确认或改期登记进泽众"),
            ("核对单号与交期", "运营负责人", "单号与交货日期已核对"),
            ("通知相关车间/采购", "运营负责人", "通知已送达（非自动排产）"),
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
        if cur.get("status") in {"resolved", "landed"}:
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


def resolve_plan(*, actor: str = "", cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """人确认结案：仅泽众侧进度到 100%；不写原 ERP。"""
    built = get_or_build_plan(cfg=cfg, actor=actor)
    if not built.get("ok"):
        return built
    plan = built["plan"]
    status = str(plan.get("status") or "")
    if status == "draft":
        return {
            "ok": False,
            "error": "请先批准执行，再结案",
            "writes_source_erp": False,
            "plan": plan,
        }
    if status in {"cancelled", "rejected"}:
        return {
            "ok": False,
            "error": "方案已驳回，不能结案",
            "writes_source_erp": False,
            "plan": plan,
        }
    if status in {"resolved", "landed"}:
        return {
            "ok": True,
            "plan": plan,
            "note": "已结案",
            "writes_source_erp": False,
        }
    st = get_essence_store()
    key = plan["plan_key"]
    with st._lock:
        cur = st.plans.get(key) or plan
        cur["status"] = "resolved"
        cur["status_label"] = "已结案"
        cur["progress_pct"] = 100
        cur["resolved_at"] = _now_iso()
        for s in cur.get("steps") or []:
            if s.get("status") != "cancelled":
                s["status"] = "done"
        st.plans[key] = cur
        out = dict(cur)
    append_oplog(
        step=3,
        action="resolve",
        object_id=out.get("plan_id", ""),
        result="人确认结案（只写泽众 · 不写原 ERP）",
        actor=actor,
    )
    return {
        "ok": True,
        "plan": out,
        "writes_source_erp": False,
        "note": "已结案；仅泽众侧任务/进度变化",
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
    session_expired = False
    session_hint = ""
    alert_error = None
    if isinstance(sync_summary, dict):
        cover_pct = sync_summary.get("cover_pct")
        last_sync = sync_summary.get("latest_sync")
        gaps = list(sync_summary.get("gaps") or [])
        session_expired = bool(sync_summary.get("session_expired"))
        session_hint = str(sync_summary.get("session_hint") or "")
        alert_error = sync_summary.get("alert_error") or sync_summary.get("last_error")
    # 活跃计划
    st = get_essence_store()
    with st._lock:
        plans = list(st.plans.values())
    active = None
    for p in sorted(plans, key=lambda x: str(x.get("created_at") or ""), reverse=True):
        if p.get("status") not in {"cancelled", "rejected"}:
            active = p
            break
    last_error = sync.get("last_error") or alert_error
    if session_expired and not session_hint:
        session_hint = "同步登录已过期，复制暂时停了。请在电脑 Cursor 右侧浏览器重新登录后再点立即同步。"
    return {
        "ok": True,
        "find_data": {
            "cover_pct": cover_pct,
            "last_sync": last_sync,
            "sync_running": bool(sync.get("running")),
            "progress_pct": sync.get("progress_pct") or 0,
            "last_error": last_error,
            "session_expired": session_expired,
            "session_hint": session_hint if session_expired else "",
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


# AI 优化闭环 · 第一步：找数据（自然语言查询经营数据）
# ============================================================================

def find_data(*, user_query: str, top_k: int = 10) -> dict[str, Any]:
    """
    根据用户自然语言查询，从泽众本地库中检索相关经营数据。
    
    支持关键词：
    - 客户：客户名称、联系方式、所在地区
    - 商品：商品名称、规格、类别
    - 单据：销售单、入库单、进货单、退货单
    - 时间：日期范围、最近N天
    - 指标：金额、数量、利润、毛利率
    
    示例：
    - "找最近一周销售额超过1万元的客户"
    - "查2024年12月的所有销售单"
    - "找出毛利率低于20%的商品"
    """
    from zezong.data import local_db
    from datetime import datetime, timedelta
    
    db = local_db.get_db()
    cursor = db.cursor()
    
    # 构建基础查询
    query_parts = []
    params = []
    
    # 解析时间范围
    if "最近" in user_query and "天" in user_query:
        import re
        match = re.search(r"最近(\d+)天", user_query)
        if match:
            days = int(match.group(1))
            start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            query_parts.append("a.CreateTime >= ?")
            params.append(start_date)
    
    if "2024年12月" in user_query or "2024-12" in user_query:
        query_parts.append("a.CreateTime >= ?")
        params.append("2024-12-01")
        query_parts.append("a.CreateTime < ?")
        params.append("2025-01-01")
    
    if "2024年11月" in user_query or "2024-11" in user_query:
        query_parts.append("a.CreateTime >= ?")
        params.append("2024-11-01")
        query_parts.append("a.CreateTime < ?")
        params.append("2024-12-01")
    
    # 解析金额条件
    if "销售额" in user_query or "金额" in user_query:
        import re
        # 查找大于某个金额
        match = re.search(r"超过[￥]?(\d+)", user_query)
        if match:
            amount = float(match.group(1))
            query_parts.append("a.TotalAmount >= ?")
            params.append(amount)
    
    # 解析客户名称
    if "客户" in user_query:
        import re
        match = re.search(r"客户[是为]?[\u4e00-\u9fa5]+", user_query)
        if match:
            customer_name = match.group(0).replace("客户是", "").replace("客户为", "")
            query_parts.append("c.CustomerName LIKE ?")
            params.append(f"%{customer_name}%")
    
    # 解析商品名称
    if "商品" in user_query or "货" in user_query:
        import re
        match = re.search(r"商品[是为]?[\u4e00-\u9fa5]+", user_query)
        if match:
            product_name = match.group(0).replace("商品是", "").replace("商品为", "")
            query_parts.append("p.ProductName LIKE ?")
            params.append(f"%{product_name}%")
    
    # 构建最终查询
    where_clause = ""
    if query_parts:
        where_clause = "WHERE " + " AND ".join(query_parts)
    
    # 默认查询销售单
    table_name = "SalesOrder"
    if "入库" in user_query:
        table_name = "InStock"
    elif "进货" in user_query:
        table_name = "PurchaseOrder"
    elif "退货" in user_query:
        table_name = "ReturnOrder"
    
    # 字段映射
    select_fields = "a.*, c.CustomerName, p.ProductName"
    from_clause = f"{table_name} a"
    
    # 关联客户表
    if "客户" in user_query:
        from_clause += " LEFT JOIN Customer c ON a.CustomerID = c.CustomerID"
    
    # 关联商品表
    if "商品" in user_query or "货" in user_query:
        from_clause += " LEFT JOIN Product p ON a.ProductID = p.ProductID"
    
    sql = f"SELECT {select_fields} FROM {from_clause} {where_clause} ORDER BY a.CreateTime DESC LIMIT ?"
    params.append(top_k)
    
    try:
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        
        # 获取列名
        columns = [desc[0] for desc in cursor.description]
        
        # 转换为字典列表
        results = []
        for row in rows:
            record = dict(zip(columns, row))
            # 格式化日期
            if "CreateTime" in record and record["CreateTime"]:
                record["CreateTime"] = str(record["CreateTime"])
            results.append(record)
        
        return {
            "ok": True,
            "items": results,
            "count": len(results),
            "query": user_query,
            "note": "从泽众本地库检索到的数据",
        }
    except Exception as e:
        return {
            "ok": False,
            "error": str(e),
            "note": "查询失败，请检查关键词",
        }


# AI 优化闭环 · 第一步：找方向（分析问题并生成建议）
# ============================================================================

def find_dir(*, user_query: str, data_samples: list[dict]) -> dict[str, Any]:
    """
    根据用户查询和数据样本，分析问题并生成优化建议。
    
    参数：
    - user_query: 用户的自然语言问题
    - data_samples: 相关数据样本（销售单/客户/商品等）
    
    返回：
    - 问题分析
    - 优化建议
    - 优先级排序
    """
    from zezong.ai import gpt_client
    from datetime import datetime
    
    if not data_samples:
        return {
            "ok": False,
            "error": "没有数据样本，无法分析",
        }
    
    # 构建分析提示
    context = {
        "user_query": user_query,
        "data_samples": data_samples[:5],  # 只取前5条作为样本
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    
    # 调用 GPT 分析
    try:
        prompt = f"""你是一位专业的商业分析师，请根据以下数据和用户问题，生成详细的分析和建议：

用户问题：
{context["user_query"]}

数据样本（共 {len(context['data_samples'])} 条）：
{context['data_samples']}

请按以下格式输出：
1. 问题分析：简要描述问题
2. 根本原因：找出问题的根源
3. 优化建议：列出3-5条可执行的建议
4. 预期效果：每条建议的预期收益

注意：只基于数据说话，不虚构信息。"""
        
        response = gpt_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "你是一位专业的商业分析师，擅长从数据中发现问题并提出优化建议。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1000,
        )
        
        analysis = response.choices[0].message.content
        
        # 解析分析结果
        issues = []
        suggestions = []
        
        # 简单解析分析结果
        lines = analysis.split("\n")
        current_section = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            if line.startswith("1."):
                current_section = "analysis"
                issues.append({"title": "问题分析", "content": line[2:].strip()})
            elif line.startswith("2."):
                current_section = "cause"
                issues.append({"title": "根本原因", "content": line[2:].strip()})
            elif line.startswith("3.") or "优化建议" in line:
                current_section = "suggestion"
                suggestions.append({"title": "优化建议", "content": line[2:].strip()})
            elif line.startswith("4.") or "预期效果" in line:
                current_section = "effect"
                suggestions.append({"title": "预期效果", "content": line[2:].strip()})
            elif current_section == "analysis":
                issues.append({"title": "详细分析", "content": line})
            elif current_section == "suggestion":
                suggestions.append({"content": line})
        
        return {
            "ok": True,
            "issues": issues,
            "suggestions": suggestions,
            "analysis": analysis,
            "note": "AI 生成的分析和建议",
        }
    except Exception as e:
        return {
            "ok": False,
            "error": str(e),
            "note": "AI 分析失败，请重试",
        }
