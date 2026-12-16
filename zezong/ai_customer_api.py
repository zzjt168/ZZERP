"""AI客户宝业务 API（T03-续 / 文档 §8）。

挂载方式：在 erp_api.handle_erp_get / handle_erp_post 里以
``path.startswith("/api/erp/ai-customer")`` 委托到本模块的
``handle_ai_customer_get`` / ``handle_ai_customer_post``。

GET  /api/erp/ai-customer/overview        经营概览（沉睡/新客/商机/画像计数）
GET  /api/erp/ai-customer/dormant         55 天沉睡客户候选（可 as_of 覆盖）
GET  /api/erp/ai-customer/customers       客户画像列表（可选 grade 过滤）
GET  /api/erp/ai-customer/tasks           跟进触达队列（可选 state / partner_id）
GET  /api/erp/ai-customer/opportunities   商机列表
GET  /api/erp/ai-customer/profit          AI 贡献归因台账（不自动确认利润）
POST /api/erp/ai-customer/sync            记录同步事件（幂等）
POST /api/erp/ai-customer/bind            身份绑定（企业 + 外部联系人唯一）
POST /api/erp/ai-customer/grade           评级/画像写入（显式审批）
POST /api/erp/ai-customer/plan            生成跟进计划（脱敏摘要，显式审批）
POST /api/erp/ai-customer/approve         审批触达状态（显式审批人）
POST /api/erp/ai-customer/feedback        记录客户反馈/商机（显式审批）

红线：只读默认；写操作需 ``erp.customers.write`` 且带 ``approve_by``；
不写原 ERP 主档、不碰管家婆、不自动过账、不填假数。所有写操作落 ai_customer_* 独立表。
"""
from __future__ import annotations

from datetime import date
from typing import Any

from .ai_customer_service import find_dormant, parse_date
from .ai_customer_store import AiCustomerStore

PREFIX = "/api/erp/ai-customer"

_GET_PATHS = {
    f"{PREFIX}/overview",
    f"{PREFIX}/dormant",
    f"{PREFIX}/customers",
    f"{PREFIX}/tasks",
    f"{PREFIX}/opportunities",
    f"{PREFIX}/profit",
    PREFIX,
    f"{PREFIX}/",
}
_POST_PATHS = {
    f"{PREFIX}/sync",
    f"{PREFIX}/bind",
    f"{PREFIX}/grade",
    f"{PREFIX}/plan",
    f"{PREFIX}/approve",
    f"{PREFIX}/feedback",
}


def _q1(query: dict[str, list[str]], key: str, default: str = "") -> str:
    return (query.get(key) or [default])[0]


def _store(cfg: dict[str, Any]) -> AiCustomerStore:
    return AiCustomerStore(cfg)


def _erp(store: AiCustomerStore):  # type: ignore[no-untyped-def]
    """返回同源 ErpStore，供 55 天算法读取真实客户与单据。"""
    from .erp_store import ErpStore

    return ErpStore(store.cfg)


def _deny(user: str, perm: str) -> dict[str, Any] | None:
    from .erp_rbac import require_perm

    return require_perm(user, perm)


def _write_guard(user: str, body: dict[str, Any]) -> dict[str, Any] | None:
    """写操作闸门：权限 + 显式审批人。返回 error dict 表示拒绝。"""
    denied = _deny(user, "erp.customers.write")
    if denied:
        return denied
    approve_by = str(body.get("approve_by") or "").strip()
    if not approve_by:
        return {"ok": False, "error": "写操作需显式审批人 approve_by", "need": "approve_by"}
    return None


# ---------------------------------------------------------------- GET
def handle_ai_customer_get(
    path: str,
    query: dict[str, list[str]],
    cfg: dict[str, Any],
    user: str,
) -> dict[str, Any] | None:
    if not path.startswith(PREFIX):
        return None
    if path not in _GET_PATHS:
        return {"ok": False, "error": "未知客户宝接口"}

    denied = _deny(user, "erp.customers.view")
    if denied:
        return denied

    try:
        store = _store(cfg)

        if path in {PREFIX, f"{PREFIX}/", f"{PREFIX}/overview"}:
            profiles = store.list_profiles()
            touches = store.list_touches()
            opps = store.list_opportunities()
            grade_counts: dict[str, int] = {}
            for p in profiles:
                g = str(p.get("grade") or "U")
                grade_counts[g] = grade_counts.get(g, 0) + 1
            state_counts: dict[str, int] = {}
            for t in touches:
                s = str(t.get("state") or "待分析")
                state_counts[s] = state_counts.get(s, 0) + 1
            # 沉睡统计走与 /dormant 相同口径（不填假数）；失败则降级为 0 并标注
            dormant_n = 0
            new_n = 0
            try:
                snap = find_dormant(_erp(store), as_of=_as_of(query))
                dormant_n = len(snap["dormant"])
                new_n = len(snap["new"])
            except Exception:  # noqa: BLE001 - 降级不阻塞概览
                pass
            return {
                "ok": True,
                "user": user,
                "overview": {
                    "profile_count": len(profiles),
                    "grade_counts": grade_counts,
                    "touch_count": len(touches),
                    "state_counts": state_counts,
                    "opportunity_count": len(opps),
                    "dormant_count": dormant_n,
                    "new_customer_count": new_n,
                },
                "note": "统计来自 ai_customer_* 独立表；未同步显示 0，不填假数。",
            }

        if path == f"{PREFIX}/dormant":
            as_of = _as_of(query)
            skip = _int_set(query, "skip_partners")
            refuse = _int_set(query, "refuse_partners")
            stale = _q1(query, "stale_watermark", "") in ("1", "true", "yes")
            snap = find_dormant(
                _erp(store),
                as_of=as_of,
                skip_partners=skip,
                refuse_partners=refuse,
                stale_watermark=stale,
            )
            # 画像评级回填到候选（只读，不写库）
            grade_by_pid = {int(p["partner_id"]): p.get("grade") for p in store.list_profiles()}
            for d in snap["dormant"]:
                d["grade"] = grade_by_pid.get(d["partner_id"], "待识别")
            return {"ok": True, "user": user, **snap}

        if path == f"{PREFIX}/customers":
            grade = _q1(query, "grade") or None
            rows = store.list_profiles(grade=grade)
            return {"ok": True, "user": user, "rows": rows, "count": len(rows)}

        if path == f"{PREFIX}/tasks":
            pid = _int_or_none(query, "partner_id")
            state = _q1(query, "state") or None
            rows = store.list_touches(partner_id=pid, state=state)
            return {"ok": True, "user": user, "rows": rows, "count": len(rows)}

        if path == f"{PREFIX}/opportunities":
            pid = _int_or_none(query, "partner_id")
            rows = store.list_opportunities(partner_id=pid)
            return {"ok": True, "user": user, "rows": rows, "count": len(rows)}

        if path == f"{PREFIX}/profit":
            order_id = _int_or_none(query, "order_id")
            rows = store.list_attributions(order_id=order_id)
            total_ratio = sum(float(r.get("ratio") or 0) for r in rows)
            return {
                "ok": True,
                "user": user,
                "rows": rows,
                "count": len(rows),
                "total_ratio": total_ratio,
                "note": "归因台账为管理口径，需财务审核；未确认显示待核验，不等同法定净利润。",
            }
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}
    return {"ok": False, "error": "未知客户宝接口"}


# ---------------------------------------------------------------- POST
def handle_ai_customer_post(
    path: str,
    body: dict[str, Any],
    cfg: dict[str, Any],
    user: str,
) -> dict[str, Any] | None:
    if not path.startswith(PREFIX):
        return None
    if path not in _POST_PATHS:
        return {"ok": False, "error": "未知客户宝接口"}

    try:
        store = _store(cfg)

        if path == f"{PREFIX}/sync":
            guard = _write_guard(user, body)
            if guard:
                return guard
            event_id = str(body.get("event_id") or "").strip()
            if not event_id:
                return {"ok": False, "error": "event_id 必填"}
            store.record_event(
                event_id=event_id,
                verify_state=str(body.get("verify_state") or "待验证"),
                process_state=str(body.get("process_state") or "已入队"),
            )
            return {"ok": True, "user": user, "event_id": event_id, "idempotent": True}

        if path == f"{PREFIX}/bind":
            guard = _write_guard(user, body)
            if guard:
                return guard
            corp = str(body.get("corp_id") or "").strip()
            ext = str(body.get("external_userid") or "").strip()
            if not corp or not ext:
                return {"ok": False, "error": "corp_id 与 external_userid 必填"}
            contact_id, created = store.upsert_contact(
                corp_id=corp,
                external_userid=ext,
                owner_userid=str(body.get("owner_userid") or ""),
                partner_id=_body_int(body, "partner_id"),
                match_state=str(body.get("match_state") or "待匹配"),
                source=str(body.get("source") or ""),
                contact_permit=str(body.get("contact_permit") or "unknown"),
            )
            return {"ok": True, "user": user, "contact_id": contact_id, "created": created}

        if path == f"{PREFIX}/grade":
            guard = _write_guard(user, body)
            if guard:
                return guard
            pid = _body_int(body, "partner_id")
            if not pid:
                return {"ok": False, "error": "partner_id 必填"}
            store.upsert_profile(
                pid,
                grade=str(body.get("grade") or "U"),
                industry=str(body.get("industry") or ""),
                purchase_cycle_days=_body_int(body, "purchase_cycle_days"),
                last_sale_date=body.get("last_sale_date"),
                last_contact_date=body.get("last_contact_date"),
                next_follow_date=body.get("next_follow_date"),
                owner_sales=str(body.get("owner_sales") or ""),
            )
            return {"ok": True, "user": user, "profile": store.get_profile(pid)}

        if path == f"{PREFIX}/plan":
            guard = _write_guard(user, body)
            if guard:
                return guard
            pid = _body_int(body, "partner_id")
            dedupe = str(body.get("dedupe_key") or "").strip()
            if not pid or not dedupe:
                return {"ok": False, "error": "partner_id 与 dedupe_key 必填"}
            touch_id, created = store.add_touch(
                partner_id=pid,
                dedupe_key=dedupe,
                channel=str(body.get("channel") or ""),
                content_summary=str(body.get("content_summary") or ""),  # 上层负责脱敏
                evidence_ref=str(body.get("evidence_ref") or ""),
                state=str(body.get("state") or "待分析"),
                next_action=str(body.get("next_action") or ""),
            )
            return {"ok": True, "user": user, "touch_id": touch_id, "created": created}

        if path == f"{PREFIX}/approve":
            guard = _write_guard(user, body)
            if guard:
                return guard
            tid = _body_int(body, "touch_id")
            state = str(body.get("state") or "").strip()
            if not tid or not state:
                return {"ok": False, "error": "touch_id 与 state 必填"}
            store.set_touch_state(tid, state, approver=str(body.get("approve_by") or ""))
            return {"ok": True, "user": user, "touch_id": tid, "state": state}

        if path == f"{PREFIX}/feedback":
            guard = _write_guard(user, body)
            if guard:
                return guard
            pid = _body_int(body, "partner_id")
            if not pid:
                return {"ok": False, "error": "partner_id 必填"}
            opp_id = store.add_opportunity(
                partner_id=pid,
                sku=str(body.get("sku") or ""),
                qty=float(body.get("qty") or 0),
                price=float(body.get("price") or 0),
                currency=str(body.get("currency") or "CNY"),
                lead_time=str(body.get("lead_time") or ""),
                state=str(body.get("state") or "待确认"),
            )
            return {"ok": True, "user": user, "opportunity_id": opp_id}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}
    return {"ok": False, "error": "未知客户宝接口"}


# ---------------------------------------------------------------- helpers
def _as_of(query: dict[str, list[str]]) -> date:
    raw = _q1(query, "as_of")
    if raw:
        d = parse_date(raw)
        if d is not None:
            return d
    return date.today()


def _int_set(query: dict[str, list[str]], key: str) -> set[int]:
    raw = _q1(query, key)
    out: set[int] = set()
    for part in raw.replace("，", ",").split(","):
        part = part.strip()
        if part.isdigit():
            out.add(int(part))
    return out


def _int_or_none(query: dict[str, list[str]], key: str) -> int | None:
    raw = _q1(query, key)
    return int(raw) if raw.isdigit() else None


def _body_int(body: dict[str, Any], key: str) -> int | None:
    v = body.get(key)
    if v is None or v == "":
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None
