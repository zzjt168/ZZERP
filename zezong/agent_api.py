"""泽众智管 · Agent 稳定 API 面（/api/agent/v1/*）。

原则：
- 给人点的界面是壳；核心经营逻辑以干净 JSON 供助手工具调用。
- 复用现有 ErpStore / essence_loop / sync_status，不另起平行业务逻辑。
- 经营查询默认只读；消灭问题人审闸门可写泽众侧（采纳/批准/驳回/结案），
  一律 writes_source_erp=false；禁止写原 ERP / 管家婆。
- 鉴权与 H5 一致（X-Zezong-Token）。
"""

from __future__ import annotations

from typing import Any

from .erp_api import _q1, _store, handle_erp_get

API_VERSION = 1
API_PREFIX = "/api/agent/v1"

# 工具发现（稳定路径表；文档与测试共用）
AGENT_TOOLS: list[dict[str, str]] = [
    {
        "tool": "issues",
        "method": "GET",
        "path": f"{API_PREFIX}/issues",
        "summary": "找方向：紧急问题清单（齐套缺料/应收超期/交期风险等）",
    },
    {
        "tool": "issue_disposition",
        "method": "POST",
        "path": f"{API_PREFIX}/issues/disposition",
        "summary": "找方向：采纳/忽略（泽众侧；未采纳则第 3 步锁定）",
    },
    {
        "tool": "ar_collection",
        "method": "GET",
        "path": f"{API_PREFIX}/ar/collection",
        "summary": "应收对账/催款：按客户或批次查超期应收",
    },
    {
        "tool": "kitting",
        "method": "GET",
        "path": f"{API_PREFIX}/kitting",
        "summary": "齐套缺料：按订单号或货号查缺口与影响单",
    },
    {
        "tool": "delivery_risk",
        "method": "GET",
        "path": f"{API_PREFIX}/delivery-risks",
        "summary": "交期风险：已逾期与三日到期",
    },
    {
        "tool": "data_watermark",
        "method": "GET",
        "path": f"{API_PREFIX}/data-watermark",
        "summary": "数据水位：覆盖率、上次同步、失败原因",
    },
    {
        "tool": "kill_plan",
        "method": "GET",
        "path": f"{API_PREFIX}/kill/plan",
        "summary": "消灭问题：只读方案（批准前）；含步骤与进度",
    },
    {
        "tool": "kill_status",
        "method": "GET",
        "path": f"{API_PREFIX}/kill/status",
        "summary": "消灭问题：闸门状态与执行进度",
    },
    {
        "tool": "kill_oplog",
        "method": "GET",
        "path": f"{API_PREFIX}/kill/oplog",
        "summary": "消灭问题：操作日志（可 export_text 给客户看红线）",
    },
    {
        "tool": "kill_approve",
        "method": "POST",
        "path": f"{API_PREFIX}/kill/approve",
        "summary": "消灭问题：人批准后才执行（只写泽众任务/进度）",
    },
    {
        "tool": "kill_reject",
        "method": "POST",
        "path": f"{API_PREFIX}/kill/reject",
        "summary": "消灭问题：驳回方案，无执行副作用",
    },
    {
        "tool": "kill_resolve",
        "method": "POST",
        "path": f"{API_PREFIX}/kill/resolve",
        "summary": "消灭问题：人确认结案（仅泽众侧）",
    },
]

# 允许的泽众侧写路径（人审闸门）；其它 POST 仍 405
AGENT_WRITE_PATHS = frozenset(
    {
        f"{API_PREFIX}/issues/disposition",
        f"{API_PREFIX}/kill/approve",
        f"{API_PREFIX}/kill/reject",
        f"{API_PREFIX}/kill/resolve",
    }
)


def _envelope(
    *,
    tool: str,
    ok: bool = True,
    error: str | None = None,
    extra: dict[str, Any] | None = None,
    readonly: bool = True,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "ok": bool(ok),
        "api": "agent",
        "version": API_VERSION,
        "tool": tool,
        "readonly": bool(readonly),
        "writes_source_erp": False,
    }
    if error:
        out["error"] = str(error)
    if extra:
        out.update(extra)
    return out


def _plain_err(msg: str, *, tool: str) -> dict[str, Any]:
    return _envelope(tool=tool, ok=False, error=str(msg))


def _int_q(query: dict[str, list[str]], key: str, default: int, *, lo: int, hi: int) -> int:
    raw = _q1(query, key, str(default))
    try:
        n = int(raw or default)
    except (TypeError, ValueError):
        n = default
    return max(lo, min(hi, n))


def handle_agent_index() -> dict[str, Any]:
    return _envelope(
        tool="index",
        extra={
            "title": "泽众智管 Agent 工具面",
            "auth": "Header X-Zezong-Token（与 /api/login 会话一致）",
            "red_lines": [
                "经营查询默认只读泽众复制库；禁止写原 ERP / 管家婆",
                "消灭问题人审闸门可写泽众侧任务/进度/日志，writes_source_erp 恒 false",
                "密码与 Token 禁止进 git / 聊天文档",
                "响应为稳定 JSON 字段，不靠 HTML",
            ],
            "tools": list(AGENT_TOOLS),
            "note": "UI 只是壳；优先把经营逻辑做成可被助手调用的 API。",
        },
    )


def _normalize_issue(it: dict[str, Any]) -> dict[str, Any]:
    """工具调用友好：id / urgency / summary / evidence_ref 稳定字段。"""
    evidence = dict(it.get("evidence") or {})
    return {
        "id": str(it.get("issue_id") or ""),
        "issue_id": str(it.get("issue_id") or ""),
        "urgency": float(it.get("urgency") or 0),
        "summary": str(it.get("summary") or it.get("title") or ""),
        "title": str(it.get("title") or ""),
        "category": str(it.get("category") or ""),
        "boss_hint": str(it.get("boss_hint") or ""),
        "priority": it.get("priority"),
        "disposition": it.get("disposition"),
        "evidence_ref": evidence,
        "source": it.get("source") or "erp_copy",
        "writable": False,
        "writes_source_erp": False,
        "readonly": True,
    }


def agent_list_issues(
    *,
    cfg: dict[str, Any],
    user: str,
    query: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    from .essence_loop import list_issues_with_disposition

    q = query or {}
    limit = _int_q(q, "limit", 50, lo=1, hi=200)
    category = (_q1(q, "category", "") or "").strip()
    try:
        listing = list_issues_with_disposition(cfg=cfg, actor=user)
    except Exception as e:  # noqa: BLE001
        return _plain_err(f"拉紧急问题失败：{e}", tool="issues")

    if not listing.get("ok"):
        return _plain_err(
            str(listing.get("error") or listing.get("note") or "找方向暂时不可用"),
            tool="issues",
        )

    items_raw = list(listing.get("items") or [])
    if category:
        items_raw = [x for x in items_raw if str(x.get("category") or "") == category]
    items_raw = items_raw[:limit]
    items = [_normalize_issue(x) for x in items_raw]
    return _envelope(
        tool="issues",
        extra={
            "title": "找方向 · 紧急问题",
            "items": items,
            "count": len(items),
            "total_available": int(listing.get("count") or len(items)),
            "adopted_count": listing.get("adopted_count"),
            "pending_count": listing.get("pending_count"),
            "data_incomplete_hint": listing.get("data_incomplete_hint"),
            "note": listing.get("note") or "按紧急度降序；点 id 可再查明细证据",
            "reuses": ["/api/erp/essence/issues"],
            "user": user,
        },
    )


def agent_ar_collection(
    *,
    cfg: dict[str, Any],
    user: str,
    query: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    q = query or {}
    days = _int_q(q, "days", 30, lo=1, hi=3650)
    limit = _int_q(q, "limit", 100, lo=1, hi=500)
    partner = (_q1(q, "partner", "") or _q1(q, "customer", "") or "").strip()
    batch = (_q1(q, "batch", "") or _q1(q, "doc_no", "") or "").strip()
    try:
        # 多取再滤，避免平行 SQL
        rep = _store(cfg).ar_collection_list(days=days, limit=min(500, max(limit * 3, limit)))
    except Exception as e:  # noqa: BLE001
        return _plain_err(f"查超期应收失败：{e}", tool="ar_collection")

    items = list(rep.get("items") or [])
    if partner:
        pl = partner.lower()
        items = [
            x
            for x in items
            if pl in str(x.get("name") or "").lower()
            or pl == str(x.get("partner_id") or "").lower()
        ]
    if batch:
        bl = batch.lower()
        filtered: list[dict[str, Any]] = []
        for x in items:
            blob = " ".join(
                str(x.get(k) or "")
                for k in ("name", "plain", "script", "last_bill_date", "bucket")
            ).lower()
            if bl in blob:
                filtered.append(x)
        items = filtered

    items = items[:limit]
    # 稳定字段：id / urgency / summary / evidence_ref
    out_items: list[dict[str, Any]] = []
    for x in items:
        pid = x.get("partner_id")
        name = str(x.get("name") or "")
        out_items.append(
            {
                "id": f"ar_{pid or name}".replace(" ", "_")[:80],
                "urgency": float(x.get("urgency") or 0),
                "summary": str(x.get("plain") or ""),
                "partner_id": pid,
                "partner_name": name,
                "overdue_amt": float(x.get("overdue_amt") or 0),
                "age_days": int(x.get("age_days") or 0),
                "bucket": x.get("bucket") or "",
                "last_bill_date": x.get("last_bill_date") or "",
                "contact": x.get("contact") or "",
                "phone": x.get("phone") or "",
                "script": x.get("script") or "",
                "evidence_ref": {
                    "kind": "ar_collection",
                    "partner_id": pid,
                    "partner_name": name,
                    "days": days,
                    "batch": batch or None,
                },
                "writes_source_erp": False,
            }
        )

    return _envelope(
        tool="ar_collection",
        extra={
            "title": rep.get("title") or "应收超期催款清单",
            "days": days,
            "partner": partner or None,
            "batch": batch or None,
            "items": out_items,
            "count": len(out_items),
            "overdue_partners": int(rep.get("overdue_partners") or 0),
            "overdue_amt_sum": float(rep.get("overdue_amt_sum") or 0),
            "note": rep.get("note") or "催款话术只复制文本，不发送、不写原 ERP",
            "reuses": ["/api/erp/ar-collection-list"],
            "user": user,
        },
    )


def agent_kitting(
    *,
    cfg: dict[str, Any],
    user: str,
    query: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    q = query or {}
    limit = _int_q(q, "limit", 50, lo=1, hi=500)
    sku = (_q1(q, "sku", "") or "").strip() or None
    doc_no = (_q1(q, "doc_no", "") or _q1(q, "order", "") or "").strip()
    try:
        rep = _store(cfg).kitting_shortage_report(
            limit=min(500, max(limit * 3, limit)) if doc_no else limit,
            sku=sku,
        )
    except Exception as e:  # noqa: BLE001
        return _plain_err(f"查齐套缺料失败：{e}", tool="kitting")

    items = list(rep.get("items") or [])
    if doc_no:
        narrowed: list[dict[str, Any]] = []
        for x in items:
            docs = list(x.get("doc_nos") or [])
            orders = list(x.get("orders") or [])
            hit = doc_no in docs or any(str(o.get("doc_no") or "") == doc_no for o in orders)
            if not hit:
                continue
            row = dict(x)
            matched_orders = [o for o in orders if str(o.get("doc_no") or "") == doc_no]
            if matched_orders:
                row["orders"] = matched_orders
                row["doc_nos"] = [doc_no]
            narrowed.append(row)
        items = narrowed[:limit]

    out_items: list[dict[str, Any]] = []
    for x in items:
        sku_v = str(x.get("sku") or "")
        out_items.append(
            {
                "id": f"kit_{sku_v}".replace(" ", "_")[:80],
                "urgency": min(97.0, 78.0 + min(float(x.get("short_qty") or 0) / 5000.0, 15.0)),
                "summary": str(x.get("plain") or ""),
                "sku": sku_v,
                "product_name": x.get("product_name") or "",
                "need_qty": float(x.get("need_qty") or 0),
                "on_hand": float(x.get("on_hand") or 0),
                "short_qty": float(x.get("short_qty") or 0),
                "order_n": int(x.get("order_n") or 0),
                "doc_nos": list(x.get("doc_nos") or []),
                "orders": list(x.get("orders") or []),
                "evidence_ref": {
                    "kind": "kitting_shortage",
                    "sku": sku_v,
                    "doc_nos": list(x.get("doc_nos") or [])[:8],
                    "filter_doc_no": doc_no or None,
                },
                "writes_source_erp": False,
            }
        )

    return _envelope(
        tool="kitting",
        extra={
            "title": rep.get("title") or "齐套缺料",
            "sku": sku,
            "doc_no": doc_no or None,
            "items": out_items,
            "count": len(out_items),
            "total_short_skus": int(rep.get("total_short_skus") or 0),
            "note": rep.get("note") or "只读复制库；无 BOM 时不拆半成品",
            "reuses": ["/api/erp/kitting-shortages"],
            "user": user,
        },
    )


def agent_delivery_risks(
    *,
    cfg: dict[str, Any],
    user: str,
    query: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    q = query or {}
    due_soon_days = _int_q(q, "due_soon_days", 3, lo=0, hi=30)
    limit = _int_q(q, "limit", 50, lo=1, hi=500)
    risk = (_q1(q, "risk", "") or "").strip() or None
    doc_no = (_q1(q, "doc_no", "") or "").strip() or None
    try:
        rep = _store(cfg).delivery_risk_report(
            due_soon_days=due_soon_days,
            limit=limit,
            risk=risk,
            doc_no=doc_no,
        )
    except Exception as e:  # noqa: BLE001
        return _plain_err(f"查交期风险失败：{e}", tool="delivery_risk")

    out_items: list[dict[str, Any]] = []
    for x in list(rep.get("items") or []):
        out_items.append(
            {
                "id": f"due_{x.get('doc_no') or x.get('id')}".replace(" ", "_")[:80],
                "urgency": float(x.get("urgency") or 0),
                "summary": str(x.get("plain") or ""),
                "doc_no": x.get("doc_no") or "",
                "doc_type": x.get("doc_type") or "",
                "type_label": x.get("type_label") or "",
                "partner_name": x.get("partner_name") or "",
                "delivery_date": x.get("delivery_date") or "",
                "days_left": x.get("days_left"),
                "risk": x.get("risk") or "",
                "risk_label": x.get("risk_label") or "",
                "total_amt": float(x.get("total_amt") or 0),
                "evidence_ref": {
                    "kind": "delivery_risk",
                    "doc_no": x.get("doc_no"),
                    "risk": x.get("risk"),
                    "delivery_date": x.get("delivery_date"),
                },
                "writes_source_erp": False,
            }
        )

    return _envelope(
        tool="delivery_risk",
        extra={
            "title": rep.get("title") or "交期风险",
            "due_soon_days": due_soon_days,
            "items": out_items,
            "count": len(out_items),
            "overdue_n": int(rep.get("overdue_n") or 0),
            "due_soon_n": int(rep.get("due_soon_n") or 0),
            "total_risk_n": int(rep.get("total_risk_n") or 0),
            "note": rep.get("note") or "风险提醒，非自动排产；不写原 ERP",
            "disclaimer": "风险提醒，非自动排产",
            "reuses": ["/api/erp/delivery-risks"],
            "user": user,
        },
    )


def _sync_summary_for_watermark(cfg: dict[str, Any], user: str) -> dict[str, Any]:
    """复用 /api/erp/gjp/sync_status 摘要，避免第二套覆盖率算法。"""
    cover_pct = None
    latest_sync = None
    gaps: list[dict[str, Any]] = []
    session_expired = False
    session_hint = ""
    alert_error = None
    fail_reason = None
    try:
        sync_j = handle_erp_get("/api/erp/gjp/sync_status", {}, cfg, user)
        if isinstance(sync_j, dict) and sync_j.get("ok"):
            sum_ = sync_j.get("summary") or {}
            cover_pct = sum_.get("cover_pct")
            latest_sync = sum_.get("latest_sync")
            for row in sync_j.get("coverage") or []:
                empty = int(row.get("empty") or 0)
                if empty > 0:
                    gaps.append(
                        {
                            "kind": row.get("kind"),
                            "label": row.get("label") or row.get("kind"),
                            "empty": empty,
                            "total": row.get("total"),
                            "cover_pct": row.get("cover_pct"),
                            "last_sync": row.get("last_sync"),
                        }
                    )
            sess = sync_j.get("session") or {}
            alert = sync_j.get("sync_alert") or {}
            session_expired = bool(
                sess.get("expired")
                or (sess.get("ok") is False and sess.get("has_token") is False)
                or (isinstance(alert, dict) and alert.get("session_expired"))
            )
            if session_expired:
                session_hint = (
                    "同步登录已过期，复制暂时停了。"
                    "请在电脑 Cursor 右侧浏览器重新登录后再点「立即同步」。"
                )
                fail_reason = session_hint
            elif isinstance(alert, dict) and alert.get("ok") is False:
                alert_error = str(
                    alert.get("title") or alert.get("message") or alert.get("error") or "复制同步失败"
                )[:200]
                fail_reason = alert_error
    except Exception as e:  # noqa: BLE001
        fail_reason = f"读取同步水位失败：{e}"
    return {
        "cover_pct": cover_pct,
        "latest_sync": latest_sync,
        "gaps": gaps,
        "session_expired": session_expired,
        "session_hint": session_hint,
        "alert_error": alert_error,
        "fail_reason": fail_reason,
    }


def agent_data_watermark(
    *,
    cfg: dict[str, Any],
    user: str,
    query: dict[str, list[str]] | None = None,  # noqa: ARG001
) -> dict[str, Any]:
    from .essence_loop import get_loop_status, sync_state_snapshot

    summary = _sync_summary_for_watermark(cfg, user)
    try:
        loop = get_loop_status(
            cfg=cfg,
            sync_summary={
                "cover_pct": summary.get("cover_pct"),
                "latest_sync": summary.get("latest_sync"),
                "gaps": summary.get("gaps") or [],
                "session_expired": summary.get("session_expired"),
                "session_hint": summary.get("session_hint") or "",
                "alert_error": summary.get("alert_error"),
            },
            actor=user,
        )
    except Exception as e:  # noqa: BLE001
        return _plain_err(f"读数据水位失败：{e}", tool="data_watermark")

    find_data = dict(loop.get("find_data") or {})
    sync_state = sync_state_snapshot()
    fail_reason = summary.get("fail_reason") or find_data.get("last_error") or sync_state.get("last_error")
    cover = find_data.get("cover_pct")
    last_sync = find_data.get("last_sync") or summary.get("latest_sync")

    return _envelope(
        tool="data_watermark",
        extra={
            "title": "数据水位",
            "cover_pct": cover,
            "last_sync_at": last_sync,
            "latest_sync": last_sync,
            "sync_running": bool(find_data.get("sync_running")),
            "progress_pct": find_data.get("progress_pct") or 0,
            "fail_reason": fail_reason,
            "session_expired": bool(find_data.get("session_expired")),
            "session_hint": find_data.get("session_hint") or "",
            "gaps": list(find_data.get("gaps") or []),
            "show_gaps_link": bool(find_data.get("show_gaps_link")),
            "sync_state": sync_state,
            "summary": {
                "cover_pct": cover,
                "last_sync_at": last_sync,
                "fail_reason": fail_reason,
                "gap_count": len(find_data.get("gaps") or []),
            },
            "note": "覆盖率与上次同步复用 sync_status / essence 找数据卡；只读。",
            "reuses": ["/api/erp/gjp/sync_status", "/api/erp/essence/status"],
            "user": user,
        },
    )


def _normalize_plan(plan: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(plan, dict):
        return None
    return {
        "id": str(plan.get("plan_id") or ""),
        "plan_id": str(plan.get("plan_id") or ""),
        "status": str(plan.get("status") or ""),
        "status_label": str(plan.get("status_label") or ""),
        "progress_pct": int(plan.get("progress_pct") or 0),
        "issue_ids": list(plan.get("issue_ids") or []),
        "step_count": int(plan.get("step_count") or len(plan.get("steps") or [])),
        "steps": list(plan.get("steps") or []),
        "created_at": plan.get("created_at"),
        "approved_at": plan.get("approved_at"),
        "rejected_at": plan.get("rejected_at"),
        "resolved_at": plan.get("resolved_at"),
        "note": plan.get("note") or "",
        "writes_source_erp": False,
        "readonly_before_approve": str(plan.get("status") or "") == "draft",
    }


def agent_kill_plan(
    *,
    cfg: dict[str, Any],
    user: str,
    query: dict[str, list[str]] | None = None,  # noqa: ARG001
) -> dict[str, Any]:
    from .essence_loop import get_or_build_plan

    try:
        built = get_or_build_plan(cfg=cfg, actor=user)
    except Exception as e:  # noqa: BLE001
        return _plain_err(f"读消灭问题方案失败：{e}", tool="kill_plan")

    if not built.get("ok"):
        return _envelope(
            tool="kill_plan",
            ok=False,
            error=str(built.get("error") or "方案暂不可用"),
            extra={
                "step3_unlocked": bool(built.get("step3_unlocked")),
                "writes_source_erp": False,
                "reuses": ["/api/erp/essence/plan"],
                "user": user,
            },
        )

    plan = _normalize_plan(built.get("plan"))
    return _envelope(
        tool="kill_plan",
        extra={
            "title": "消灭问题 · 方案",
            "plan": plan,
            "step3_unlocked": True,
            "readonly_before_approve": bool(built.get("readonly_before_approve")),
            "note": "批准前只读；批准后才在泽众侧落任务；禁止写原 ERP",
            "reuses": ["/api/erp/essence/plan"],
            "user": user,
        },
    )


def agent_kill_status(
    *,
    cfg: dict[str, Any],
    user: str,
    query: dict[str, list[str]] | None = None,  # noqa: ARG001
) -> dict[str, Any]:
    from .essence_loop import get_loop_status

    try:
        loop = get_loop_status(cfg=cfg, actor=user)
    except Exception as e:  # noqa: BLE001
        return _plain_err(f"读消灭问题状态失败：{e}", tool="kill_status")

    kill = dict(loop.get("kill") or {})
    find_dir = dict(loop.get("find_dir") or {})
    plan = _normalize_plan(kill.get("plan"))
    unlocked = bool(kill.get("unlocked") or find_dir.get("step3_unlocked"))
    return _envelope(
        tool="kill_status",
        extra={
            "title": "消灭问题 · 闸门状态",
            "unlocked": unlocked,
            "lock_hint": kill.get("lock_hint") or "请先在「找方向」采纳至少一条问题",
            "adopted_count": find_dir.get("adopted_count"),
            "pending_count": find_dir.get("pending_count"),
            "plan": plan,
            "progress_pct": int((plan or {}).get("progress_pct") or 0),
            "status": (plan or {}).get("status") or ("locked" if not unlocked else "ready"),
            "status_label": (plan or {}).get("status_label")
            or ("未解锁" if not unlocked else "待生成方案"),
            "note": "未批准无执行副作用；批准后仅泽众任务/进度变化",
            "reuses": ["/api/erp/essence/status"],
            "user": user,
        },
    )


def agent_kill_oplog(
    *,
    cfg: dict[str, Any],  # noqa: ARG001
    user: str,
    query: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    from .essence_loop import get_oplog

    q = query or {}
    limit = _int_q(q, "limit", 80, lo=1, hi=200)
    try:
        log = get_oplog(limit=limit)
    except Exception as e:  # noqa: BLE001
        return _plain_err(f"读操作日志失败：{e}", tool="kill_oplog")

    items = []
    for r in list(log.get("items") or []):
        items.append(
            {
                "id": str(r.get("id") or ""),
                "at": r.get("at"),
                "actor": r.get("actor"),
                "step": r.get("step"),
                "action": r.get("action"),
                "object_id": r.get("object_id") or "",
                "result": r.get("result") or "",
                "summary": str(r.get("result") or r.get("action") or ""),
                "writes_source_erp": False,
                "evidence_ref": {
                    "kind": "essence_oplog",
                    "action": r.get("action"),
                    "object_id": r.get("object_id"),
                },
            }
        )
    return _envelope(
        tool="kill_oplog",
        extra={
            "title": "消灭问题 · 操作日志",
            "items": items,
            "count": len(items),
            "export_text": log.get("export_text") or "",
            "export_note": log.get("export_note")
            or "可复制给客户看红线：全程 writes_source_erp=false",
            "note": "全流程操作可导出；不含密码/Token",
            "reuses": ["/api/erp/essence/oplog"],
            "user": user,
        },
    )


def agent_issue_disposition(
    *,
    cfg: dict[str, Any],
    user: str,
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    from .essence_loop import set_disposition

    b = body if isinstance(body, dict) else {}
    try:
        out = set_disposition(
            issue_id=str(b.get("issue_id") or b.get("id") or ""),
            action=str(b.get("action") or b.get("disposition") or ""),
            actor=user,
            cfg=cfg,
        )
    except ValueError as e:
        return _envelope(
            tool="issue_disposition",
            ok=False,
            readonly=False,
            error=str(e),
            extra={"user": user},
        )
    except Exception as e:  # noqa: BLE001
        return _envelope(
            tool="issue_disposition",
            ok=False,
            readonly=False,
            error=f"记录采纳/忽略失败：{e}",
            extra={"user": user},
        )

    return _envelope(
        tool="issue_disposition",
        ok=bool(out.get("ok")),
        readonly=False,
        extra={
            "disposition": out.get("disposition"),
            "adopted_count": out.get("adopted_count"),
            "step3_unlocked": out.get("step3_unlocked"),
            "note": out.get("note") or "选择只记泽众侧，不写原 ERP",
            "reuses": ["/api/erp/essence/disposition"],
            "user": user,
        },
    )


def agent_kill_approve(
    *,
    cfg: dict[str, Any],
    user: str,
    body: dict[str, Any] | None = None,  # noqa: ARG001
) -> dict[str, Any]:
    from .essence_loop import approve_plan

    try:
        out = approve_plan(actor=user, cfg=cfg)
    except Exception as e:  # noqa: BLE001
        return _envelope(
            tool="kill_approve",
            ok=False,
            readonly=False,
            error=f"批准失败：{e}",
            extra={"user": user},
        )
    if not out.get("ok"):
        return _envelope(
            tool="kill_approve",
            ok=False,
            readonly=False,
            error=str(out.get("error") or "批准失败"),
            extra={
                "plan": _normalize_plan(out.get("plan")),
                "reuses": ["/api/erp/essence/approve"],
                "user": user,
            },
        )
    return _envelope(
        tool="kill_approve",
        readonly=False,
        extra={
            "plan": _normalize_plan(out.get("plan")),
            "note": out.get("note") or "已在泽众侧落任务/通知；不写原 ERP",
            "side_effects": "zezong_tasks_only",
            "reuses": ["/api/erp/essence/approve"],
            "user": user,
        },
    )


def agent_kill_reject(
    *,
    cfg: dict[str, Any],
    user: str,
    body: dict[str, Any] | None = None,  # noqa: ARG001
) -> dict[str, Any]:
    from .essence_loop import reject_plan

    try:
        out = reject_plan(actor=user, cfg=cfg)
    except Exception as e:  # noqa: BLE001
        return _envelope(
            tool="kill_reject",
            ok=False,
            readonly=False,
            error=f"驳回失败：{e}",
            extra={"user": user},
        )
    if not out.get("ok"):
        return _envelope(
            tool="kill_reject",
            ok=False,
            readonly=False,
            error=str(out.get("error") or "驳回失败"),
            extra={
                "plan": _normalize_plan(out.get("plan")),
                "reuses": ["/api/erp/essence/reject"],
                "user": user,
            },
        )
    return _envelope(
        tool="kill_reject",
        readonly=False,
        extra={
            "plan": _normalize_plan(out.get("plan")),
            "note": out.get("note") or "已驳回；无执行副作用",
            "side_effects": "none",
            "reuses": ["/api/erp/essence/reject"],
            "user": user,
        },
    )


def agent_kill_resolve(
    *,
    cfg: dict[str, Any],
    user: str,
    body: dict[str, Any] | None = None,  # noqa: ARG001
) -> dict[str, Any]:
    from .essence_loop import resolve_plan

    try:
        out = resolve_plan(actor=user, cfg=cfg)
    except Exception as e:  # noqa: BLE001
        return _envelope(
            tool="kill_resolve",
            ok=False,
            readonly=False,
            error=f"结案失败：{e}",
            extra={"user": user},
        )
    if not out.get("ok"):
        return _envelope(
            tool="kill_resolve",
            ok=False,
            readonly=False,
            error=str(out.get("error") or "结案失败"),
            extra={
                "plan": _normalize_plan(out.get("plan")),
                "reuses": ["/api/erp/essence/resolve"],
                "user": user,
            },
        )
    return _envelope(
        tool="kill_resolve",
        readonly=False,
        extra={
            "plan": _normalize_plan(out.get("plan")),
            "note": out.get("note") or "已结案；仅泽众侧",
            "side_effects": "zezong_tasks_only",
            "reuses": ["/api/erp/essence/resolve"],
            "user": user,
        },
    )


def handle_agent_get(
    path: str,
    query: dict[str, list[str]],
    cfg: dict[str, Any],
    user: str,
) -> dict[str, Any]:
    """路由入口：GET；未知路径返回白话错误。"""
    p = (path or "").rstrip("/") or "/api/agent/v1"
    if p in {"/api/agent", "/api/agent/v1"}:
        return handle_agent_index()
    if p == f"{API_PREFIX}/issues":
        return agent_list_issues(cfg=cfg, user=user, query=query)
    if p == f"{API_PREFIX}/ar/collection":
        return agent_ar_collection(cfg=cfg, user=user, query=query)
    if p == f"{API_PREFIX}/kitting":
        return agent_kitting(cfg=cfg, user=user, query=query)
    if p == f"{API_PREFIX}/delivery-risks":
        return agent_delivery_risks(cfg=cfg, user=user, query=query)
    if p == f"{API_PREFIX}/data-watermark":
        return agent_data_watermark(cfg=cfg, user=user, query=query)
    if p == f"{API_PREFIX}/kill/plan":
        return agent_kill_plan(cfg=cfg, user=user, query=query)
    if p == f"{API_PREFIX}/kill/status":
        return agent_kill_status(cfg=cfg, user=user, query=query)
    if p == f"{API_PREFIX}/kill/oplog":
        return agent_kill_oplog(cfg=cfg, user=user, query=query)
    return _plain_err(
        f"没有这个 Agent 接口：{path}。请打开 GET /api/agent/v1 看工具列表。",
        tool="unknown",
    )


def handle_agent_post(
    path: str,
    body: dict[str, Any],
    cfg: dict[str, Any],
    user: str,
) -> dict[str, Any]:
    """泽众侧人审写入口；未知写路径交给 write_rejected。"""
    p = (path or "").rstrip("/")
    if p not in AGENT_WRITE_PATHS:
        return handle_agent_write_rejected(path)
    if p == f"{API_PREFIX}/issues/disposition":
        return agent_issue_disposition(cfg=cfg, user=user, body=body)
    if p == f"{API_PREFIX}/kill/approve":
        return agent_kill_approve(cfg=cfg, user=user, body=body)
    if p == f"{API_PREFIX}/kill/reject":
        return agent_kill_reject(cfg=cfg, user=user, body=body)
    if p == f"{API_PREFIX}/kill/resolve":
        return agent_kill_resolve(cfg=cfg, user=user, body=body)
    return handle_agent_write_rejected(path)


def handle_agent_write_rejected(path: str) -> dict[str, Any]:
    """非人审闸门的写请求拒绝（白话）。"""
    return _envelope(
        tool="write_rejected",
        ok=False,
        readonly=True,
        error=(
            f"Agent 接口不允许这个写入：{path}。"
            "仅开放找方向采纳/忽略与消灭问题批准/驳回/结案（只写泽众）；"
            "禁止写原 ERP / 管家婆。"
        ),
        extra={"path": path, "allowed_writes": sorted(AGENT_WRITE_PATHS)},
    )
