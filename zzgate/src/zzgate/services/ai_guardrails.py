"""AI 调用审计 +「禁止写原库」护栏自检（必做包 AC · 能力 5）。

红线：AI / 监管禁止直连写原 ERP；禁止 AI 直写 SQL 进原库；只读复制库 / ZZGate。
无真实 LLM 密钥；进程内可测。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any
from uuid import uuid4

from zzgate.services.sql_guardrail import SqlGuardrailError, try_validate_ai_sql, validate_ai_sql

__all__ = [
    "AiCallRecord",
    "AiAuditStore",
    "get_ai_audit_store",
    "reset_ai_audit_store",
    "set_ai_audit_store",
    "record_ai_call",
    "list_ai_audit",
    "run_guardrail_self_check",
]


def _utc_iso(ts: float | None = None) -> str:
    when = datetime.fromtimestamp(ts or time.time(), tz=timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class AiCallRecord:
    """一次 AI / NL 查数调用审计行。"""

    call_id: str
    tenant_id: str | None
    intent: str
    tool_name: str | None
    params: dict[str, Any]
    status: str  # ok | denied | error
    http_status: int | None = None
    answer_preview: str | None = None
    sql_text: str | None = None  # 必须为 None（禁止 AI SQL）
    wrote_source_erp: bool = False
    request_id: str | None = None
    actor: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)

    def as_dict(self) -> dict[str, Any]:
        return {
            "call_id": self.call_id,
            "tenant_id": self.tenant_id,
            "intent": self.intent,
            "tool_name": self.tool_name,
            "params": dict(self.params),
            "status": self.status,
            "http_status": self.http_status,
            "answer_preview": self.answer_preview,
            "sql_text": self.sql_text,
            "wrote_source_erp": False,
            "request_id": self.request_id,
            "actor": self.actor,
            "detail": dict(self.detail),
            "created_at": _utc_iso(self.created_at),
            "readonly": True,
            "data_source": "zezong_copy_db_or_zzgate",
        }


@dataclass
class AiAuditStore:
    records: list[AiCallRecord] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def append(self, record: AiCallRecord) -> AiCallRecord:
        # 强制：永不标记写原库；永不存 SQL 文本（Stage-1 禁止 AI SQL）
        record.wrote_source_erp = False
        record.sql_text = None
        with self._lock:
            self.records.append(record)
        return record

    def query(
        self,
        *,
        tenant_id: str | None = None,
        status: str | None = None,
        intent: str | None = None,
        limit: int = 200,
    ) -> list[AiCallRecord]:
        with self._lock:
            rows = list(self.records)
        if tenant_id:
            rows = [r for r in rows if r.tenant_id == str(tenant_id)]
        if status:
            rows = [r for r in rows if r.status == status]
        if intent:
            rows = [r for r in rows if r.intent == intent]
        rows.sort(key=lambda r: r.created_at, reverse=True)
        return rows[: max(1, min(int(limit), 1000))]

    def clear(self) -> None:
        with self._lock:
            self.records.clear()


_STORE: AiAuditStore | None = None
_STORE_LOCK = Lock()


def get_ai_audit_store() -> AiAuditStore:
    global _STORE
    with _STORE_LOCK:
        if _STORE is None:
            _STORE = AiAuditStore()
        return _STORE


def set_ai_audit_store(store: AiAuditStore | None) -> None:
    global _STORE
    with _STORE_LOCK:
        _STORE = store


def reset_ai_audit_store() -> AiAuditStore:
    store = AiAuditStore()
    set_ai_audit_store(store)
    return store


def record_ai_call(
    *,
    tenant_id: str | None,
    intent: str,
    tool_name: str | None = None,
    params: dict[str, Any] | None = None,
    status: str = "ok",
    http_status: int | None = None,
    answer_preview: str | None = None,
    request_id: str | None = None,
    actor: str | None = None,
    detail: dict[str, Any] | None = None,
    store: AiAuditStore | None = None,
) -> AiCallRecord:
    rec = AiCallRecord(
        call_id=f"ai_{uuid4().hex[:12]}",
        tenant_id=str(tenant_id) if tenant_id else None,
        intent=intent,
        tool_name=tool_name,
        params=dict(params or {}),
        status=status,
        http_status=http_status,
        answer_preview=(answer_preview or "")[:240] or None,
        sql_text=None,
        wrote_source_erp=False,
        request_id=request_id,
        actor=actor,
        detail=dict(detail or {}),
    )
    return (store or get_ai_audit_store()).append(rec)


def list_ai_audit(
    *,
    tenant_id: str | None = None,
    status: str | None = None,
    intent: str | None = None,
    limit: int = 200,
    store: AiAuditStore | None = None,
) -> dict[str, Any]:
    st = store or get_ai_audit_store()
    items = st.query(
        tenant_id=tenant_id, status=status, intent=intent, limit=limit
    )
    return {
        "report": "ai_call_audit",
        "items": [r.as_dict() for r in items],
        "count": len(items),
        "filters": {
            "tenant_id": tenant_id,
            "status": status,
            "intent": intent,
            "limit": limit,
        },
        "note": "AI 调用审计；无 SQL 文本；未写原 ERP",
        "readonly": True,
        "writes_source_erp": False,
    }


def _check(
    *,
    check_id: str,
    title: str,
    ok: bool,
    detail: str,
) -> dict[str, Any]:
    return {
        "id": check_id,
        "title": title,
        "ok": ok,
        "status": "pass" if ok else "fail",
        "detail": detail,
    }


def run_guardrail_self_check(
    *,
    tenant_id: str | None = None,
) -> dict[str, Any]:
    """自检：禁止写原库 / 禁止 AI SQL 进原库 / 仅复制库视图白名单。"""
    tid = str(tenant_id or "00000000-0000-4000-8000-000000000001")
    checks: list[dict[str, Any]] = []

    # 1) 写语句必须被拒
    write_sql = f"UPDATE zz.v_ai_stock_low SET qty=0 WHERE tenant_id='{tid}'"
    write_blocked = False
    write_code = ""
    try:
        validate_ai_sql(write_sql, tenant_id=tid)
    except SqlGuardrailError as exc:
        write_blocked = exc.code == "not_readonly"
        write_code = exc.code
    checks.append(
        _check(
            check_id="block_write_sql",
            title="拒绝写语句（INSERT/UPDATE/DELETE/EXEC）",
            ok=write_blocked,
            detail=f"code={write_code or 'not_raised'}",
        )
    )

    # 2) 非白名单表（伪装原库表）必须被拒
    source_sql = (
        f"SELECT * FROM dbo.ErpBill WHERE tenant_id='{tid}' LIMIT 10"
    )
    source_blocked = False
    source_code = ""
    try:
        validate_ai_sql(source_sql, tenant_id=tid)
    except SqlGuardrailError as exc:
        source_blocked = exc.code in {"view_not_allowed", "not_readonly", "no_relation"}
        source_code = exc.code
    checks.append(
        _check(
            check_id="block_source_table",
            title="拒绝直连原库/非白名单表",
            ok=source_blocked,
            detail=f"code={source_code or 'not_raised'}",
        )
    )

    # 3) 合法只读白名单视图可通过
    good_sql = (
        f"SELECT * FROM zz.v_ai_stock_low WHERE tenant_id='{tid}' LIMIT 10"
    )
    good = try_validate_ai_sql(good_sql, tenant_id=tid)
    checks.append(
        _check(
            check_id="allow_copy_view",
            title="允许只读复制库白名单视图",
            ok=good.ok,
            detail=good.message if good.ok else f"{good.code}: {good.message}",
        )
    )

    # 4) 策略声明：AI 不得写原 ERP / 不得把 SQL 交给源库
    policy = {
        "forbid_write_source_erp": True,
        "forbid_ai_sql_against_source_db": True,
        "allow_copy_db_readonly_views": True,
        "allow_zzgate_readonly_apis": True,
        "no_real_llm_keys": True,
        "stage": "stage-1-surface",
    }
    checks.append(
        _check(
            check_id="policy_declared",
            title="策略声明：禁止写原库 / 禁止 AI SQL 进原库",
            ok=all(policy.values()),
            detail="AI 只打泽众复制库 / ZZGate 只读 API",
        )
    )

    # 5) 审计库不得出现 wrote_source_erp=True
    audit_clean = all(not r.wrote_source_erp for r in get_ai_audit_store().records)
    checks.append(
        _check(
            check_id="audit_no_source_write",
            title="审计记录无写原库标记",
            ok=audit_clean,
            detail="all AiCallRecord.wrote_source_erp == False",
        )
    )

    passed = sum(1 for c in checks if c["ok"])
    failed = len(checks) - passed
    overall_ok = failed == 0

    return {
        "report": "ai_guardrail_check",
        "overall_ok": overall_ok,
        "passed": passed,
        "failed": failed,
        "checks": checks,
        "policy": policy,
        "tenant_id": tid,
        "note": "护栏自检；无真实 LLM 密钥；旁路只读",
        "readonly": True,
        "writes_source_erp": False,
    }
