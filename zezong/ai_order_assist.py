"""AI 助手录单：一句话 → 销售订单 / 销售单 / 进货订单 草稿。

优先规则引擎（不依赖本地大模型开机）；若 oMLX 已在线可可选增强理解。
只生成 **草稿**，不过账，由员工核对后保存或过账。
"""
from __future__ import annotations

import json
import re
from typing import Any

from .erp_store import DOC_TYPES, ErpStore
from .local_llm_client import LocalLlmClient, extract_json_block

# 意图 → 单据类型
INTENT_DOC = {
    "so": "so",  # 销售订单
    "outbound": "outbound",  # 销售单（出库）
    "po": "po",  # 进货订单
}

EXAMPLES = [
    "给华为卖 100 个端子，单价 2.5",
    "向东莞华美采购 50 箱包装袋，单价 1.2",
    "开销售单：客户张三，商品 A 货号 20 件",
    "帮客户李总下销售订单，绣花线 30 卷单价 8",
]


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", str(s or "")).lower()


def detect_doc_type(text: str) -> tuple[str, str]:
    """返回 (doc_type, reason)。"""
    t = text or ""
    if re.search(r"采购|进货|供应商|向.+订|跟.+订货|进货订单|采购单|采购合同", t):
        return "po", "话里提到采购/进货/供应商"
    if re.search(r"销售单|出库|发货单|出货", t) and not re.search(r"销售订单|销售合同", t):
        return "outbound", "话里提到销售单/出库"
    if re.search(r"销售订单|销售合同|卖给|卖给客户|给.+卖|客户.+要|下单给客户", t):
        return "so", "话里提到销售订单/卖给客户"
    if re.search(r"订单", t) and not re.search(r"采购|进货", t):
        return "so", "提到订单，默认按销售订单"
    return "so", "未明确类型，默认销售订单（草稿可改）"


def _score_name_in_text(name: str, text: str) -> int:
    n = str(name or "").strip()
    if len(n) < 2:
        return 0
    if n in text:
        return len(n)
    # 忽略空格再比
    if _norm(n) and _norm(n) in _norm(text):
        return len(n)
    return 0


def match_partner(text: str, partners: list[dict[str, Any]], *, prefer_kind: str) -> dict[str, Any] | None:
    """在话术里找最长命中的往来单位。"""
    best: dict[str, Any] | None = None
    best_score = 0
    for p in partners:
        kind = str(p.get("kind") or "")
        if prefer_kind == "supplier" and kind == "customer":
            continue
        if prefer_kind == "customer" and kind == "supplier":
            continue
        score = _score_name_in_text(str(p.get("name") or ""), text)
        if score > best_score:
            best_score = score
            best = p
    if best_score >= 2:
        return best
    # 正则兜底：给X / 向X / 客户X / 供应商X
    m = re.search(
        r"(?:给|向|跟|为|客户|供应商|厂商)[\s:：]*([^\s,，。；;的要卖买采购订开]{2,20})",
        text,
    )
    if m:
        guess = m.group(1).strip()
        guess = re.sub(r"(卖|买|采购|订|要|开).*$", "", guess).strip()
        skip = {"供应商", "客户", "厂商", "公司", "单位", "对方"}
        if len(guess) >= 2 and guess not in skip:
            return {"name": guess, "id": None, "kind": prefer_kind, "_guess": True}
    return None


def _find_product_token(text: str, cand: str) -> int:
    """在话术中定位品名/货号；短货号与纯数字避免误吃「100」里的「00」。"""
    cand = str(cand or "").strip()
    if len(cand) < 2:
        return -1
    # 纯数字或极短货号：必须边界清晰，且不能嵌在更大数字里
    if cand.isdigit() or len(cand) <= 2:
        for m in re.finditer(re.escape(cand), text):
            i, j = m.start(), m.end()
            left = text[i - 1] if i > 0 else ""
            right = text[j] if j < len(text) else ""
            if cand.isdigit():
                if left.isdigit() or right.isdigit():
                    continue
            elif left.isalnum() or right.isalnum():
                continue
            return i
        return -1
    return text.find(cand)


def match_products(text: str, products: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """从商品档匹配出现在话术中的品；按名称长度降序避免短词抢匹配。"""
    hits: list[dict[str, Any]] = []
    used_spans: list[tuple[int, int]] = []
    ranked = sorted(
        products,
        key=lambda p: (
            max(len(str(p.get("name") or "")), len(str(p.get("sku") or ""))),
            1 if str(p.get("name") or "").strip() else 0,
        ),
        reverse=True,
    )
    for p in ranked:
        name = str(p.get("name") or "").strip()
        sku = str(p.get("sku") or "").strip()
        pos = -1
        key = ""
        # 优先长品名，再货号
        for cand in (name, sku):
            if len(cand) < 2:
                continue
            i = _find_product_token(text, cand)
            if i >= 0:
                pos, key = i, cand
                break
        if pos < 0:
            continue
        end = pos + len(key)
        if any(not (end <= a or pos >= b) for a, b in used_spans):
            continue
        used_spans.append((pos, end))
        hits.append({**p, "_span": (pos, end), "_key": key})
    return hits


def _nearby_qty_price(text: str, span: tuple[int, int] | None = None) -> tuple[float, float]:
    """在全文或命中品附近抽数量、单价。"""
    window = text
    if span:
        a, b = span
        window = text[max(0, a - 24) : min(len(text), b + 40)]
    qty = 0.0
    price = 0.0
    mq = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:个|件|箱|卷|米|套|包|PCS|pcs|只|台|条|打)",
        window,
    )
    if not mq:
        mq = re.search(r"(?:数量|qty)[:：\s]*(\d+(?:\.\d+)?)", window, re.I)
    if mq:
        qty = float(mq.group(1))
    mp = re.search(
        r"(?:单价|价格|单价为|@|￥|¥)\s*(\d+(?:\.\d+)?)",
        window,
    )
    if not mp:
        mp = re.search(r"(\d+(?:\.\d+)?)\s*元(?:/|/每)?", window)
    if mp:
        price = float(mp.group(1))
    # 全文再扫一次（品名附近没写全时）
    if qty <= 0:
        mq2 = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:个|件|箱|卷|米|套|包|PCS|pcs|只|台|条)",
            text,
        )
        if mq2:
            qty = float(mq2.group(1))
    if price <= 0:
        mp2 = re.search(r"(?:单价|价格|@)\s*(\d+(?:\.\d+)?)", text)
        if mp2:
            price = float(mp2.group(1))
    return qty, price


def _free_product_guess(text: str) -> str:
    """无档案命中时，粗抽品名片段。"""
    t = str(text or "")
    # 去掉往来引导与单据类型词，保留后面的品名词
    t = re.sub(
        r"(?:给|向|跟|为)\s*[^\s,，。；;]{1,16}?(?:卖|买|采购|订货|订)",
        " ",
        t,
    )
    t = re.sub(
        r"(客户|供应商|厂商|销售单|销售订单|进货订单|采购单|采购合同|开|单价|价格|单价为)",
        " ",
        t,
    )
    t = re.sub(r"\d+(?:\.\d+)?\s*(?:个|件|箱|卷|米|套|包|元|PCS|pcs|只|台|条|打)?", " ", t)
    t = re.sub(r"[,，。；;@￥¥]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    parts = [p for p in t.split() if 2 <= len(p) <= 30]
    # 去掉单位量词残片
    skip = {"箱", "个", "件", "卷", "套", "包", "只", "台", "条", "打", "米"}
    parts = [p for p in parts if p not in skip]
    return parts[-1] if parts else "待确认商品"


def rule_parse(text: str, store: ErpStore) -> dict[str, Any]:
    text = str(text or "").strip()
    if not text:
        raise ValueError("请先说一句话，例如：给华为卖100个端子单价2.5")

    doc_type, reason = detect_doc_type(text)
    prefer = "supplier" if doc_type == "po" else "customer"
    partners = store.list_partners(None)
    products = store.list_products()

    partner = match_partner(text, partners, prefer_kind=prefer)
    partner_name = str((partner or {}).get("name") or "").strip() or ("未命名供应商" if prefer == "supplier" else "未命名客户")
    partner_matched = bool(partner and not partner.get("_guess") and partner.get("id") is not None)
    if partner and partner.get("_guess"):
        partner_matched = False

    prod_hits = match_products(text, products)
    lines: list[dict[str, Any]] = []
    warnings: list[str] = []

    if prod_hits:
        for h in prod_hits:
            span = h.get("_span")
            qty, price = _nearby_qty_price(text, span if isinstance(span, tuple) else None)
            if qty <= 0:
                qty = 1.0
                warnings.append(f"{h.get('name')}：未听清数量，先按 1，请改")
            if price <= 0:
                if doc_type == "po":
                    price = float(h.get("cost") or 0)
                else:
                    price = float(h.get("price") or 0)
            lines.append(
                {
                    "sku": str(h.get("sku") or h.get("name") or ""),
                    "product_name": str(h.get("name") or h.get("sku") or ""),
                    "qty": qty,
                    "price": price,
                    "warehouse": str(h.get("warehouse") or "默认仓").split(",")[0] or "默认仓",
                    "matched": True,
                }
            )
    else:
        qty, price = _nearby_qty_price(text)
        if qty <= 0:
            qty = 1.0
            warnings.append("未听清数量，先按 1，请改")
        pname = _free_product_guess(text)
        warnings.append(f"商品档案未匹配到「{pname}」，草稿里可改成正式货号")
        lines.append(
            {
                "sku": pname,
                "product_name": pname,
                "qty": qty,
                "price": price,
                "warehouse": "默认仓",
                "matched": False,
            }
        )

    if not partner_matched:
        warnings.append(f"往来单位「{partner_name}」未精确匹配档案，保存草稿时会建档或请改名")

    confidence = 0.55
    if partner_matched:
        confidence += 0.2
    if any(ln.get("matched") for ln in lines):
        confidence += 0.15
    if any(float(ln.get("qty") or 0) > 1 for ln in lines):
        confidence += 0.05
    if any(float(ln.get("price") or 0) > 0 for ln in lines):
        confidence += 0.05
    confidence = min(0.95, confidence)

    return {
        "ok": True,
        "engine": "rules",
        "doc_type": doc_type,
        "doc_type_label": DOC_TYPES.get(doc_type, doc_type),
        "intent_reason": reason,
        "partner": partner_name,
        "partner_matched": partner_matched,
        "warehouse": "默认仓",
        "lines": lines,
        "note": f"[AI助手录单] {text[:80]}",
        "source_text": text,
        "warnings": warnings,
        "confidence": round(confidence, 2),
        "examples": EXAMPLES,
    }


def _llm_enhance(text: str, base: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    """oMLX 已开机时增强；失败则原样返回。"""
    client = LocalLlmClient(cfg)
    ok, msg = client.healthy()
    if not ok:
        base["llm"] = {"used": False, "reason": msg}
        return base
    system = (
        "你是泽众智管 ERP 录单助手。根据员工一句话，输出 JSON（不要其它文字）："
        '{"doc_type":"so|outbound|po","partner":"往来名称","lines":[{"product_name":"","sku":"","qty":1,"price":0}],'
        '"note":"","warnings":[]}。'
        "so=销售订单 outbound=销售单(出库) po=进货订单。数量单价必须是数字。"
    )
    try:
        raw = client.chat(system, f"员工说：{text}\n规则引擎初稿：{json.dumps(base, ensure_ascii=False)[:1200]}")
        data = extract_json_block(raw)
        if not isinstance(data, dict):
            base["llm"] = {"used": True, "reason": "返回非 JSON，沿用规则"}
            return base
        out = dict(base)
        dt = str(data.get("doc_type") or "").strip()
        if dt in INTENT_DOC:
            out["doc_type"] = dt
            out["doc_type_label"] = DOC_TYPES.get(dt, dt)
        if data.get("partner"):
            out["partner"] = str(data["partner"]).strip()
        if isinstance(data.get("lines"), list) and data["lines"]:
            lines = []
            for ln in data["lines"]:
                if not isinstance(ln, dict):
                    continue
                lines.append(
                    {
                        "sku": str(ln.get("sku") or ln.get("product_name") or ln.get("name") or "SKU"),
                        "product_name": str(ln.get("product_name") or ln.get("name") or "商品"),
                        "qty": float(ln.get("qty") or 1),
                        "price": float(ln.get("price") or 0),
                        "warehouse": str(ln.get("warehouse") or out.get("warehouse") or "默认仓"),
                        "matched": False,
                    }
                )
            if lines:
                out["lines"] = lines
        if data.get("note"):
            out["note"] = str(data["note"])
        extra_w = data.get("warnings") if isinstance(data.get("warnings"), list) else []
        out["warnings"] = list(out.get("warnings") or []) + [str(w) for w in extra_w]
        out["engine"] = "rules+llm"
        out["llm"] = {"used": True, "reason": msg}
        out["confidence"] = min(0.98, float(out.get("confidence") or 0.7) + 0.08)
        return out
    except Exception as e:  # noqa: BLE001
        base["llm"] = {"used": False, "reason": str(e)[:120]}
        return base


def parse_utterance(
    text: str,
    store: ErpStore,
    cfg: dict[str, Any] | None = None,
    *,
    use_llm: bool = True,
) -> dict[str, Any]:
    draft = rule_parse(text, store)
    if use_llm and cfg is not None:
        draft = _llm_enhance(text, draft, cfg)
    return draft


def create_draft_from_parse(
    store: ErpStore,
    parsed: dict[str, Any],
    *,
    user: str,
) -> dict[str, Any]:
    """把解析结果落成草稿单据（不过账）。"""
    doc_type = str(parsed.get("doc_type") or "so")
    if doc_type not in {"so", "po", "outbound"}:
        raise ValueError("仅支持销售订单 / 销售单 / 进货订单")
    lines_in = parsed.get("lines") or []
    lines = []
    for ln in lines_in:
        if not isinstance(ln, dict):
            continue
        qty = float(ln.get("qty") or 0)
        if qty <= 0:
            continue
        lines.append(
            {
                "sku": str(ln.get("sku") or ln.get("product_name") or ln.get("name") or "SKU"),
                "product_name": str(ln.get("product_name") or ln.get("name") or "商品"),
                "qty": qty,
                "price": float(ln.get("price") or 0),
                "warehouse": str(ln.get("warehouse") or parsed.get("warehouse") or "默认仓"),
            }
        )
    if not lines:
        raise ValueError("没有有效明细行，请改话术或手工补行")
    doc = store.create_document(
        doc_type,
        partner_name=str(parsed.get("partner") or "未命名往来"),
        warehouse=str(parsed.get("warehouse") or "默认仓"),
        remark=str(parsed.get("note") or "")[:200],
        created_by=user,
        lines=lines,
    )
    return {
        "ok": True,
        "doc": doc,
        "parse": parsed,
        "hint": "已生成草稿，请核对后再过账；可在「业务草稿」里打开。",
    }
