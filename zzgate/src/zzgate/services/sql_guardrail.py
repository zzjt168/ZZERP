"""AI / 问数 SQL 护栏（规范第七章 · 必做包 C 安全测试）。

必须：仅 SELECT、白名单视图、强制 tenant_id、LIMIT。
不依赖模型自觉；静态校验失败即拒绝。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable
from uuid import UUID

from zzgate.adapters.base import ForbiddenWriteError, assert_readonly_sql

# AI 仅允许查询的视图（与 db/sql/005_ai_views.sql + 008_alerts_biz_daily.sql 对齐）
ALLOWED_AI_VIEWS: frozenset[str] = frozenset(
    {
        "zz.v_ai_sales_daily",
        "zz.v_ai_ar_top",
        "zz.v_ai_stock_low",
        "zz.v_ai_biz_daily",
        "v_ai_sales_daily",
        "v_ai_ar_top",
        "v_ai_stock_low",
        "v_ai_biz_daily",
    }
)

_FORBIDDEN_MULTI = re.compile(r";\s*\S", re.IGNORECASE)
_LIMIT_RE = re.compile(r"\bLIMIT\s+(\d+)\b", re.IGNORECASE)
_FROM_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+([a-zA-Z_][\w]*(?:\.[a-zA-Z_][\w]*)?)",
    re.IGNORECASE,
)
_TENANT_PREDICATE = re.compile(
    r"\btenant_id\s*=\s*(?:'[^']+'|:[a-zA-Z_]\w*|\$\d+|zz\.current_tenant_id\s*\(\s*\))",
    re.IGNORECASE,
)


class SqlGuardrailError(ValueError):
    """Raised when AI SQL fails static guardrail checks."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class GuardrailResult:
    sql: str
    ok: bool = True
    code: str = "ok"
    message: str = "ok"


def _normalize(sql: str) -> str:
    return sql.strip().rstrip(";").strip()


def extract_relations(sql: str) -> list[str]:
    return [m.group(1) for m in _FROM_RE.finditer(sql)]


def validate_ai_sql(
    sql: str,
    *,
    tenant_id: UUID | str | None = None,
    max_limit: int = 500,
    allowed_views: Iterable[str] | None = None,
) -> str:
    """静态校验 AI 生成 SQL；通过则返回规范化 SQL（可能注入 LIMIT）。"""
    if not sql or not str(sql).strip():
        raise SqlGuardrailError("empty_sql", "SQL is empty")

    text = _normalize(sql)
    if _FORBIDDEN_MULTI.search(sql.strip()):
        raise SqlGuardrailError("multi_statement", "multiple statements are forbidden")

    try:
        assert_readonly_sql(text)
    except ForbiddenWriteError as exc:
        raise SqlGuardrailError("not_readonly", str(exc)) from exc

    allowed = frozenset(v.lower() for v in (allowed_views or ALLOWED_AI_VIEWS))
    relations = extract_relations(text)
    if not relations:
        raise SqlGuardrailError("no_relation", "SQL must reference a whitelisted view")
    for rel in relations:
        if rel.lower() not in allowed:
            raise SqlGuardrailError(
                "view_not_allowed",
                f"relation {rel!r} is not in AI whitelist",
            )

    if tenant_id is not None:
        tid = str(tenant_id)
        if not _TENANT_PREDICATE.search(text):
            raise SqlGuardrailError(
                "missing_tenant_predicate",
                "SQL must filter by tenant_id (or zz.current_tenant_id())",
            )
        # 若字面量写了别的租户 UUID，拒绝
        literal_tenants = re.findall(
            r"tenant_id\s*=\s*'([0-9a-fA-F-]{36})'",
            text,
            flags=re.IGNORECASE,
        )
        for lit in literal_tenants:
            if lit.lower() != tid.lower():
                raise SqlGuardrailError(
                    "tenant_mismatch",
                    "SQL tenant_id literal does not match authenticated tenant",
                )

    limit_match = _LIMIT_RE.search(text)
    if not limit_match:
        text = f"{text} LIMIT {min(100, max_limit)}"
    else:
        lim = int(limit_match.group(1))
        if lim <= 0 or lim > max_limit:
            raise SqlGuardrailError(
                "limit_out_of_range",
                f"LIMIT must be 1..{max_limit}, got {lim}",
            )

    return text


def try_validate_ai_sql(sql: str, **kwargs) -> GuardrailResult:
    try:
        out = validate_ai_sql(sql, **kwargs)
        return GuardrailResult(sql=out)
    except SqlGuardrailError as exc:
        return GuardrailResult(sql=sql, ok=False, code=exc.code, message=exc.message)
