"""自然语言查数 Demo（必做包 AC · 能力 6 · Stage-1）。

用户自然语言 → mock 意图路由 → 预定义只读 API（复制库 fixture）→ 白话答案。
禁止：真实 LLM 密钥、AI 生成 SQL、写原 ERP、打管家婆 API。
"""

from __future__ import annotations

import re
from typing import Any

from zzgate.services.ai_guardrails import record_ai_call
from zzgate.services.readonly_data import ReadonlyStore, get_store

# 工具白名单（仅只读；对应泽众/ZZGate 查询）
ALLOWED_TOOLS: frozenset[str] = frozenset(
    {
        "stock.lookup",
        "balance.ar_top",
        "balance.partner",
        "summary.period",
    }
)

WRITE_INTENT_RE = re.compile(
    r"(改库存|删单|删除单据|写入|改账|开单|录入|调账|UPDATE|INSERT|DELETE|改价格)",
    re.IGNORECASE,
)

STOCK_RE = re.compile(
    r"(还剩|库存|哪个仓|多少货|查.?库存|stock)",
    re.IGNORECASE,
)
AR_RE = re.compile(
    r"(欠款|谁欠|应收|往来|欠多少|ar\b)",
    re.IGNORECASE,
)
SUMMARY_RE = re.compile(
    r"(本月|这周|本周|销收|经营|摘要|summary|毛利|销售额)",
    re.IGNORECASE,
)

SKU_CODE_RE = re.compile(r"\b(SKU-?\d+)\b", re.IGNORECASE)
PARTNER_CODE_RE = re.compile(r"\b(C-\d+|S-\d+)\b", re.IGNORECASE)
PARTNER_NAME_RE = re.compile(r"(演示客户[甲乙丙丁]|客户[甲乙丙丁])")

__all__ = [
    "ALLOWED_TOOLS",
    "mock_parse_intent",
    "run_nl_query_demo",
    "fen_to_yuan_str",
]


def fen_to_yuan_str(fen: int | None) -> str:
    if fen is None:
        return "—"
    return f"{int(fen) / 100:.2f} 元"


def mock_parse_intent(question: str) -> dict[str, Any]:
    """Mock 解析（无真实 LLM）：固定路由到白名单工具。"""
    text = (question or "").strip()
    if not text:
        return {
            "intent": "empty",
            "tool_name": None,
            "params": {},
            "denied": True,
            "deny_reason": "empty_question",
        }
    if WRITE_INTENT_RE.search(text):
        return {
            "intent": "write_forbidden",
            "tool_name": None,
            "params": {},
            "denied": True,
            "deny_reason": "write_or_mutate_request",
        }

    sku_m = SKU_CODE_RE.search(text)
    sku = sku_m.group(1).upper().replace("SKU", "SKU") if sku_m else None
    if sku and not sku.startswith("SKU-"):
        sku = sku.replace("SKU", "SKU-") if sku.startswith("SKU") else sku

    partner_m = PARTNER_CODE_RE.search(text)
    partner_code = partner_m.group(1).upper() if partner_m else None
    if partner_code is None:
        name_m = PARTNER_NAME_RE.search(text)
        if name_m:
            name = name_m.group(1)
            if "甲" in name:
                partner_code = "C-001"
            elif "乙" in name:
                partner_code = "C-002"

    if STOCK_RE.search(text) or sku:
        return {
            "intent": "stock_query",
            "tool_name": "stock.lookup",
            "params": {"sku_code": sku, "q": text},
            "denied": False,
            "deny_reason": None,
        }
    if AR_RE.search(text):
        if partner_code:
            return {
                "intent": "ar_partner",
                "tool_name": "balance.partner",
                "params": {"partner_code": partner_code},
                "denied": False,
                "deny_reason": None,
            }
        return {
            "intent": "ar_top",
            "tool_name": "balance.ar_top",
            "params": {"limit": 5},
            "denied": False,
            "deny_reason": None,
        }
    if SUMMARY_RE.search(text):
        return {
            "intent": "summary",
            "tool_name": "summary.period",
            "params": {},
            "denied": False,
            "deny_reason": None,
        }

    return {
        "intent": "unknown",
        "tool_name": None,
        "params": {},
        "denied": True,
        "deny_reason": "no_matching_readonly_tool",
    }


def _exec_tool(
    tool_name: str,
    params: dict[str, Any],
    store: ReadonlyStore,
) -> tuple[dict[str, Any], str]:
    """执行白名单工具；返回 (payload, answer_zh)。"""
    if tool_name not in ALLOWED_TOOLS:
        raise PermissionError(f"tool not in whitelist: {tool_name}")

    if tool_name == "stock.lookup":
        sku = params.get("sku_code")
        rows = store.stock(sku_code=sku)
        if not rows and not sku:
            # 尝试从商品名模糊：取全部库存
            rows = store.stock()
        items = [
            {
                "sku_code": r.get("sku_code"),
                "warehouse_code": r.get("warehouse_code"),
                "qty_on_hand": r.get("qty_on_hand"),
                "qty_available": r.get("qty_available"),
            }
            for r in rows
        ]
        if not items:
            answer = "查不到库存（复制库无匹配行）。"
        elif sku:
            parts = [
                f"{i['warehouse_code']} 仓剩 {i['qty_on_hand']}"
                for i in items
            ]
            answer = f"{sku}：" + "；".join(parts) + "（数据来自泽众复制库）。"
        else:
            answer = (
                f"共 {len(items)} 条库存行（数据来自泽众复制库）；"
                "可带 SKU 再问。"
            )
        return {
            "api": "GET /api/v1/stock",
            "items": items,
            "count": len(items),
        }, answer

    if tool_name == "balance.ar_top":
        bals = store.balances(balance_side="AR")
        name_by = {
            str(p.get("partner_code")): p.get("name")
            for p in store.partners(limit=500)
        }
        bals_sorted = sorted(
            bals, key=lambda b: int(b.get("closing_fen") or 0), reverse=True
        )
        limit = int(params.get("limit") or 5)
        top = bals_sorted[: max(1, min(limit, 50))]
        items = [
            {
                "partner_code": b.get("partner_code"),
                "partner_name": b.get("partner_name")
                or name_by.get(str(b.get("partner_code"))),
                "closing_fen": int(b.get("closing_fen") or 0),
                "closing_yuan": fen_to_yuan_str(int(b.get("closing_fen") or 0)),
            }
            for b in top
        ]
        if not items:
            answer = "查不到应收余额。"
        else:
            head = items[0]
            answer = (
                f"欠款最多的是 {head.get('partner_name') or head['partner_code']}，"
                f"约 {head['closing_yuan']}（数据来自泽众复制库）。"
            )
        return {
            "api": "GET /api/v1/balance",
            "items": items,
            "count": len(items),
            "amounts_unit": "fen",
        }, answer

    if tool_name == "balance.partner":
        code = str(params.get("partner_code") or "")
        bals = store.balances(balance_side="AR", partner_code=code)
        fen = sum(int(b.get("closing_fen") or 0) for b in bals)
        name = None
        for b in bals:
            if b.get("partner_name"):
                name = b.get("partner_name")
                break
        if not bals:
            partners = store.partners(q=code, limit=5)
            name = partners[0].get("name") if partners else None
            answer = f"未找到 {code} 的应收余额。"
        else:
            answer = (
                f"{name or code} 欠款约 {fen_to_yuan_str(fen)}"
                "（数据来自泽众复制库）。"
            )
        return {
            "api": "GET /api/v1/balance",
            "partner_code": code,
            "partner_name": name,
            "closing_fen": fen,
            "closing_yuan": fen_to_yuan_str(fen),
            "amounts_unit": "fen",
        }, answer

    # summary.period
    summary = store.summary()
    sales = int(summary.get("sales_fen") or 0)
    gp = summary.get("gross_profit_fen")
    ar = int(summary.get("ar_fen") or 0)
    answer = (
        f"本期销售约 {fen_to_yuan_str(sales)}，"
        f"毛利约 {fen_to_yuan_str(gp if gp is not None else None)}，"
        f"应收约 {fen_to_yuan_str(ar)}"
        "（数据来自泽众复制库经营摘要）。"
    )
    return {
        "api": "GET /api/v1/summary",
        "summary": summary,
        "amounts_unit": "fen",
    }, answer


def run_nl_query_demo(
    question: str,
    *,
    tenant_id: str | None = None,
    store: ReadonlyStore | None = None,
    request_id: str | None = None,
    actor: str | None = None,
    record_audit: bool = True,
) -> dict[str, Any]:
    """跑通 Stage-1 NL 查数：mock 路由 → 只读工具 → 白话答案。"""
    st = store or get_store()
    tid = str(tenant_id or st.tenant_id)
    parsed = mock_parse_intent(question)

    if parsed.get("denied"):
        reason = parsed.get("deny_reason") or "denied"
        answer = (
            "这个我不能做：涉及改账/写入/删单请到应用端（原 ERP）或人工处理。"
            if reason == "write_or_mutate_request"
            else (
                "请先输入问题。"
                if reason == "empty_question"
                else "暂时只支持查库存、欠款/往来、经营摘要；请换个问法。"
            )
        )
        if record_audit:
            record_ai_call(
                tenant_id=tid,
                intent=str(parsed.get("intent")),
                tool_name=None,
                params={"question": question},
                status="denied",
                http_status=200,
                answer_preview=answer,
                request_id=request_id,
                actor=actor,
                detail={"deny_reason": reason},
            )
        return {
            "report": "nl_query_demo",
            "question": question,
            "intent": parsed.get("intent"),
            "tool_name": None,
            "params": {},
            "denied": True,
            "deny_reason": reason,
            "answer": answer,
            "result": None,
            "sql_text": None,
            "model": "mock-router-v1",
            "llm_key_used": False,
            "data_source": "zezong_copy_db",
            "writes_source_erp": False,
            "readonly": True,
            "tenant_id": tid,
        }

    tool = str(parsed.get("tool_name") or "")
    params = dict(parsed.get("params") or {})
    payload, answer = _exec_tool(tool, params, st)

    if record_audit:
        record_ai_call(
            tenant_id=tid,
            intent=str(parsed.get("intent")),
            tool_name=tool,
            params=params,
            status="ok",
            http_status=200,
            answer_preview=answer,
            request_id=request_id,
            actor=actor,
            detail={"api": payload.get("api")},
        )

    return {
        "report": "nl_query_demo",
        "question": question,
        "intent": parsed.get("intent"),
        "tool_name": tool,
        "params": params,
        "denied": False,
        "deny_reason": None,
        "answer": answer,
        "result": payload,
        "sql_text": None,
        "model": "mock-router-v1",
        "llm_key_used": False,
        "data_source": "zezong_copy_db",
        "writes_source_erp": False,
        "readonly": True,
        "tenant_id": tid,
        "note": "Stage-1：mock 解析→白名单只读 API；禁止 SQL / 禁止写原库",
    }
