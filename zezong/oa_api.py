"""OA HTTP 片段：通讯录 / 待办 / 审批（供手机服务挂载）。"""
from __future__ import annotations

from typing import Any, Callable


JsonFn = Callable[[int, dict[str, Any]], None]


def handle_oa_get(
    path: str,
    *,
    user: str,
    cfg: dict[str, Any],
    json_out: JsonFn,
) -> bool:
    from .oa_rules import can_approve_kind, contacts_directory
    from .oa_store import OaStore

    store = OaStore(cfg)

    if path == "/api/contacts":
        json_out(200, {"ok": True, "sections": contacts_directory()})
        return True

    if path == "/api/todo/summary":
        pending = [
            a
            for a in store.list_approvals_for_user(user, scope="todo")
            if can_approve_kind(user, a["kind"])
        ]
        json_out(200, {"ok": True, **store.todo_summary(user, len(pending))})
        return True

    if path == "/api/todo/feed":
        pending = [
            a
            for a in store.list_approvals_for_user(user, scope="todo")
            if can_approve_kind(user, a["kind"])
        ]
        mine = store.list_approvals_for_user(user, scope="mine")
        notifs = store.list_notifications(user, limit=30)
        json_out(
            200,
            {
                "ok": True,
                "pending_approve": pending,
                "my_approvals": mine[:20],
                "notifications": notifs,
                "summary": store.todo_summary(user, len(pending)),
            },
        )
        return True

    if path.startswith("/api/approve/") and path.count("/") == 3:
        # /api/approve/123
        try:
            aid = int(path.rsplit("/", 1)[-1])
        except ValueError:
            json_out(400, {"ok": False, "error": "单号无效"})
            return True
        ap = store.get_approval(aid)
        if not ap:
            json_out(404, {"ok": False, "error": "单据不存在"})
            return True
        # 申请人或有审批权可见
        if ap["applicant"] != user and not can_approve_kind(user, ap["kind"]):
            json_out(403, {"ok": False, "error": "无权查看"})
            return True
        ap["can_decide"] = ap["status"] == "pending" and can_approve_kind(user, ap["kind"])
        json_out(200, {"ok": True, "approval": ap})
        return True

    return False


def handle_oa_post(
    path: str,
    body: dict[str, Any],
    *,
    user: str,
    cfg: dict[str, Any],
    json_out: JsonFn,
) -> bool:
    from .oa_rules import approver_candidates, can_approve_kind
    from .oa_store import KIND_LABELS, OaStore

    store = OaStore(cfg)

    if path == "/api/todo/read":
        nid = body.get("id")
        store.mark_read(user, int(nid) if nid else None)
        json_out(200, {"ok": True})
        return True

    if path == "/api/approve/create":
        kind = str(body.get("kind") or "").strip()
        if kind not in KIND_LABELS:
            json_out(400, {"ok": False, "error": "类型不对（leave/expense/seal_use）"})
            return True
        payload = dict(body.get("payload") or {})
        # 基础校验
        if kind == "leave":
            if not payload.get("start") or not payload.get("end"):
                json_out(400, {"ok": False, "error": "请填写请假起止日期"})
                return True
            reason = str(payload.get("reason") or "").strip()
            if not reason:
                json_out(400, {"ok": False, "error": "请填写请假事由"})
                return True
            title = f"请假 {payload.get('start')} ~ {payload.get('end')}"
        elif kind == "expense":
            try:
                amount = float(payload.get("amount") or 0)
            except (TypeError, ValueError):
                amount = 0
            if amount <= 0:
                json_out(400, {"ok": False, "error": "请填写报销金额"})
                return True
            payload["amount"] = amount
            cat = str(payload.get("category") or "报销").strip()
            title = f"{cat} ¥{amount:g}"
            if not str(payload.get("reason") or "").strip():
                json_out(400, {"ok": False, "error": "请填写报销说明"})
                return True
        else:  # seal_use
            company = str(payload.get("company") or "").strip()
            if not company:
                json_out(400, {"ok": False, "error": "请填写用章公司/印章"})
                return True
            title = f"用章 · {company}"
            if not str(payload.get("reason") or "").strip():
                json_out(400, {"ok": False, "error": "请填写用章事由"})
                return True
        notify = approver_candidates(kind)
        ap = store.create_approval(
            kind=kind,
            applicant=user,
            title=title,
            payload=payload,
            notify_users=notify,
        )
        json_out(200, {"ok": True, "approval": ap, "notified": len(notify)})
        return True

    if path == "/api/approve/decide":
        try:
            aid = int(body.get("id") or 0)
        except (TypeError, ValueError):
            aid = 0
        if not aid:
            json_out(400, {"ok": False, "error": "缺少单号"})
            return True
        ap = store.get_approval(aid)
        if not ap:
            json_out(404, {"ok": False, "error": "单据不存在"})
            return True
        if not can_approve_kind(user, ap["kind"]):
            json_out(403, {"ok": False, "error": "你没有这单的审批权"})
            return True
        if ap["applicant"] == user:
            json_out(403, {"ok": False, "error": "不能审批自己的单据"})
            return True
        approve = bool(body.get("approve"))
        note = str(body.get("note") or "")
        try:
            out = store.decide(aid, decided_by=user, approve=approve, note=note)
        except ValueError as e:
            json_out(400, {"ok": False, "error": str(e)})
            return True
        json_out(200, {"ok": True, "approval": out})
        return True

    return False
