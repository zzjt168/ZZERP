"""AI 助手录单 —— 一句话意图 → 销售/采购等单据草稿。

优先本地规则（不依赖暖模型）；oMLX 在线时可选增强，**绝不自动拉起** oMLX。
"""
from __future__ import annotations

import re
from typing import Any

from .erp_store import ErpStore
from .omlx_client import OmlxClient, extract_json_block

DOC_LABELS: dict[str, str] = {
    "so": "销售订单",
    "po": "采购订单",
    "outbound": "销售出库单",
    "inbound": "进货单",
    "sales_return": "销售退货单",
    "purchase_return": "进货退货单",
}

# 意图关键词（先匹配更具体的）
_INTENT_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"销退|销售退|退货给客户|客户退"), "sales_return"),
    (re.compile(r"采退|进货退|退给供应商|退供应商"), "purchase_return"),
    (re.compile(r"出库|发货|送货|装车发"), "outbound"),
    (re.compile(r"入库|收货|到货入库"), "inbound"),
    (re.compile(r"采购|进货|向.{0,24}订货|找供应商|订一批"), "po"),
    (re.compile(r"销售订单|销订|开销订|客户要|客户.{0,12}要|卖给|销售给|给.{0,20}卖|开一张销"), "so"),
    (re.compile(r"销售|卖|出货给|报价成交"), "so"),
]

_PARTNER_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?:向|跟|找)\s*(?P<p>[\u4e00-\u9fffA-Za-z0-9（）()\-·]{2,20}?)\s*(?:采购|进货|订货|订|拿货)"),
    re.compile(r"(?:给|卖给|销售给)\s*(?P<p>[\u4e00-\u9fffA-Za-z0-9（）()\-·]{2,20}?)\s*(?:卖|开|发|送|出库)?"),
    re.compile(r"(?:客户|买家|经销商)\s*(?P<p>[\u4e00-\u9fffA-Za-z0-9（）()\-·]{2,16}?)\s*(?:要|买|订|采购|销售|出货|发)"),
    re.compile(r"(?:供应商|厂家|厂商)\s*(?P<p>[\u4e00-\u9fffA-Za-z0-9（）()\-·]{2,16}?)\s*(?:采购|进货|订|要)?"),
]

_LINE_PAT = re.compile(
    r"(?P<name>[\u4e00-\u9fffA-Za-z0-9（）()\-·/]{1,40}?)"
    r"\s*(?P<qty>\d+(?:\.\d+)?)\s*(?P<unit>个|件|箱|盒|包|米|套|卷|pcs|PCS|只|台|袋)?"
    r"(?:\s*(?:单价|@|×|x|X|\*)\s*(?P<price>\d+(?:\.\d+)?)(?:元)?)?",
    re.I,
)

_QTY_ONLY = re.compile(
    r"(?P<qty>\d+(?:\.\d+)?)\s*(?P<unit>个|件|箱|盒|包|米|套|卷|pcs|PCS|只|台|袋)",
    re.I,
)

_PRICE_PAT = re.compile(r"(?:单价|价格|售价|进价)\s*(?P<price>\d+(?:\.\d+)?)\s*元?")

_STOP_PARTNER = frozenset(
    {
        "客户", "供应商", "厂家", "公司", "一批", "今天", "明天", "草稿",
        "销售", "采购", "订单", "出库", "入库", "退货",
    }
)

LLM_SYSTEM = """你是进销存录单助理。根据员工一句话，输出唯一 JSON 对象（不要解释）：
{
  "doc_type": "so|po|outbound|inbound|sales_return|purchase_return",
  "partner": "往来单位名称",
  "warehouse": "默认仓",
  "lines": [{"product_name":"品名","qty":数量数字,"price":单价数字}],
  "note": "简短备注",
  "confidence": 0到1
}
规则：卖给客户/销售→so；采购/进货→po；发货出库→outbound；收货入库→inbound。
数量必须>0；没有单价填0。只输出 JSON。
"""


def _guess_doc_type(text: str) -> str:
    for pat, dtype in _INTENT_RULES:
        if pat.search(text):
            return dtype
    return "so"


def _extract_partner(text: str) -> str:
    for pat in _PARTNER_PATTERNS:
        m = pat.search(text)
        if not m:
            continue
        p = str(m.group("p") or "").strip(" ，,。.;；")
        if len(p) >= 2 and p not in _STOP_PARTNER:
            return p
    return ""


def _match_partner(name: str, partners: list[dict[str, Any]], *, kind: str) -> str:
    raw = (name or "").strip()
    if not raw:
        return ""
    cands = [
        p
        for p in partners
        if p.get("kind") in {kind, "both", None} or kind == "both"
    ]
    if not cands:
        cands = partners
    for p in cands:
        n = str(p.get("name") or "")
        if n == raw:
            return n
    for p in cands:
        n = str(p.get("name") or "")
        if raw in n or n in raw:
            return n
    return raw


def _product_in_text(needle: str, text: str) -> bool:
    """短品名避免嵌进「包装厂」这类词；长名允许子串。"""
    n = (needle or "").strip()
    if not n or n not in text:
        return False
    if len(n) <= 2:
        return bool(re.search(rf"(?<![\u4e00-\u9fffA-Za-z0-9]){re.escape(n)}(?![\u4e00-\u9fffA-Za-z0-9])", text))
    return True


def _best_product(text: str, products: list[dict[str, Any]]) -> dict[str, Any] | None:
    best: dict[str, Any] | None = None
    best_score = 0
    for p in products:
        name = str(p.get("name") or "").strip()
        sku = str(p.get("sku") or "").strip()
        score = 0
        if name and _product_in_text(name, text):
            score = len(name) * 10
        elif sku and len(sku) >= 2 and _product_in_text(sku, text):
            score = len(sku) * 8
        if score > best_score:
            best_score = score
            best = p
    return best


def _extract_lines(text: str, products: list[dict[str, Any]], *, doc_type: str) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    default_price = 0.0
    pm = _PRICE_PAT.search(text)
    if pm:
        default_price = float(pm.group("price"))

    # 先用目录最长命中 + 数量，最稳
    catalog = _best_product(text, products)
    qm = _QTY_ONLY.search(text)
    if catalog and qm:
        qty = float(qm.group("qty") or 0)
        if qty > 0:
            price = default_price
            if price <= 0:
                price = (
                    float(catalog.get("price") or 0)
                    if doc_type in {"so", "outbound", "sales_return"}
                    else float(catalog.get("cost") or catalog.get("price") or 0)
                )
            cname = str(catalog.get("name") or "")
            spoken = cname
            idx = text.find(cname)
            if idx >= 0:
                j = idx + len(cname)
                while j < len(text) and "\u4e00" <= text[j] <= "\u9fff":
                    j += 1
                spoken = text[idx:j] or cname
            return [
                {
                    "sku": str(catalog.get("sku") or cname),
                    "product_name": spoken,
                    "qty": qty,
                    "price": price,
                    "matched": True,
                }
            ]

    for m in _LINE_PAT.finditer(text):
        name = str(m.group("name") or "").strip(" ，,。.;；的")
        name = re.sub(
            r"^(?:采购|进货|销售|卖给|给|向|客户|供应商|开|做|录)\s*",
            "",
            name,
        )
        # 去掉已识别的往来前缀噪音
        name = re.sub(r"^[\u4e00-\u9fffA-Za-z0-9（）()\-·]{2,16}?(?:卖|采购|进货|要)", "", name)
        if len(name) < 1 or name in _STOP_PARTNER:
            continue
        if re.fullmatch(r"\d+(?:\.\d+)?", name):
            continue
        qty = float(m.group("qty") or 0)
        if qty <= 0:
            continue
        price = float(m.group("price") or 0) or default_price
        hit = _best_product(name, products)
        if hit and (
            str(hit.get("name") or "") == name
            or name in str(hit.get("name") or "")
            or str(hit.get("name") or "") in name
        ):
            # 优先更长的目录名
            pname = str(hit.get("name") or name)
            if len(name) > len(pname) and name.startswith(pname):
                # 句子里写了更长品名且目录只有短名：保留原话品名，仍挂 sku
                pname = name
            sku = str(hit.get("sku") or pname)
            if price <= 0:
                price = (
                    float(hit.get("price") or 0)
                    if doc_type in {"so", "outbound", "sales_return"}
                    else float(hit.get("cost") or hit.get("price") or 0)
                )
            matched = True
        else:
            pname, sku, matched = name, name, False
        lines.append(
            {
                "sku": sku,
                "product_name": pname,
                "qty": qty,
                "price": price,
                "matched": matched,
            }
        )

    if lines:
        seen: set[str] = set()
        uniq = []
        for ln in lines:
            k = str(ln.get("product_name") or "")
            if k in seen:
                continue
            seen.add(k)
            uniq.append(ln)
        return uniq

    if catalog:
        return [
            {
                "sku": str(catalog.get("sku") or catalog.get("name")),
                "product_name": str(catalog.get("name") or ""),
                "qty": 1.0,
                "price": float(catalog.get("price") or 0),
                "matched": True,
                "guess_qty": True,
            }
        ]
    return []


def _rule_parse(text: str, store: ErpStore) -> dict[str, Any]:
    t = text.strip()
    dtype = _guess_doc_type(t)
    partners = store.list_partners()
    products = store.list_products()
    kind = "supplier" if dtype in {"po", "inbound", "purchase_return"} else "customer"
    partner_raw = _extract_partner(t)
    partner = _match_partner(partner_raw, partners, kind=kind) if partner_raw else ""
    if not partner:
        # 从往来名册扫最长命中
        best = ""
        for p in partners:
            n = str(p.get("name") or "")
            if len(n) >= 2 and n in t and len(n) > len(best):
                if p.get("kind") in {kind, "both"} or True:
                    best = n
        partner = best
    lines = _extract_lines(t, products, doc_type=dtype)
    conf = 0.35
    if partner:
        conf += 0.25
    if lines:
        conf += 0.25
    if any(ln.get("matched") for ln in lines):
        conf += 0.1
    if _INTENT_RULES[0][0].search(t) or any(p.search(t) for p, _ in _INTENT_RULES[:6]):
        conf += 0.05
    conf = min(0.95, conf)
    return {
        "doc_type": dtype,
        "doc_label": DOC_LABELS.get(dtype, dtype),
        "partner": partner or ("未命名供应商" if kind == "supplier" else "未命名客户"),
        "warehouse": "默认仓",
        "lines": lines,
        "note": f"[AI助手录单] {t[:80]}",
        "confidence": round(conf, 2),
        "engine": "rules",
        "warnings": _warnings(dtype, partner, lines, t),
    }


def _warnings(dtype: str, partner: str, lines: list[dict[str, Any]], text: str) -> list[str]:
    w: list[str] = []
    if not lines:
        w.append("未识别到商品明细，请改写句子或生成后手工补行")
    elif any(ln.get("guess_qty") for ln in lines):
        w.append("数量未写清，已暂填 1，请核对")
    if partner.startswith("未命名"):
        w.append("未识别往来单位，请核对抬头")
    if not any(p.search(text) for p, _ in _INTENT_RULES):
        w.append(f"意图不明确，默认按「{DOC_LABELS.get(dtype, dtype)}」")
    if lines and all(float(ln.get("price") or 0) <= 0 for ln in lines):
        w.append("单价为 0，请核对价格")
    return w


def _llm_parse(text: str, cfg: dict[str, Any]) -> dict[str, Any] | None:
    client = OmlxClient(cfg)
    ok, msg = client.healthy()
    if not ok:
        return None
    try:
        raw = client.chat(LLM_SYSTEM, f"员工原话：\n{text[:2000]}")
        data = extract_json_block(raw)
        if not isinstance(data, dict):
            return None
        dtype = str(data.get("doc_type") or "so").strip()
        if dtype not in DOC_LABELS:
            dtype = "so"
        lines_in = data.get("lines") or []
        lines = []
        for ln in lines_in:
            if not isinstance(ln, dict):
                continue
            pname = str(ln.get("product_name") or ln.get("name") or "").strip()
            qty = float(ln.get("qty") or 0)
            if not pname or qty <= 0:
                continue
            lines.append(
                {
                    "sku": str(ln.get("sku") or pname),
                    "product_name": pname,
                    "qty": qty,
                    "price": float(ln.get("price") or 0),
                    "matched": False,
                }
            )
        conf = float(data.get("confidence") or 0.7)
        return {
            "doc_type": dtype,
            "doc_label": DOC_LABELS.get(dtype, dtype),
            "partner": str(data.get("partner") or "").strip() or "未命名往来",
            "warehouse": str(data.get("warehouse") or "默认仓").strip() or "默认仓",
            "lines": lines,
            "note": str(data.get("note") or f"[AI助手录单] {text[:80]}"),
            "confidence": round(min(0.98, max(0.4, conf)), 2),
            "engine": "omlx",
            "warnings": [],
            "llm_status": msg,
        }
    except Exception:  # noqa: BLE001
        return None


def parse_intent(text: str, cfg: dict[str, Any], *, prefer_llm: bool = True) -> dict[str, Any]:
    text = (text or "").strip()
    if not text:
        return {"ok": False, "error": "请先说一句话，例如：给华南电子卖端子连接器 100个 单价2.5"}
    store = ErpStore(cfg)
    rule = _rule_parse(text, store)
    llm = _llm_parse(text, cfg) if prefer_llm else None
    if llm and llm.get("lines"):
        # 用规则补全往来/商品匹配
        partners = store.list_partners()
        products = store.list_products()
        kind = "supplier" if llm["doc_type"] in {"po", "inbound", "purchase_return"} else "customer"
        llm["partner"] = _match_partner(str(llm.get("partner") or ""), partners, kind=kind) or llm["partner"]
        enriched = []
        for ln in llm["lines"]:
            hit = _best_product(str(ln.get("product_name") or ""), products)
            if hit:
                ln = {
                    **ln,
                    "sku": str(hit.get("sku") or ln.get("sku")),
                    "product_name": str(hit.get("name") or ln.get("product_name")),
                    "matched": True,
                    "price": float(ln.get("price") or 0)
                    or (
                        float(hit.get("price") or 0)
                        if llm["doc_type"] in {"so", "outbound", "sales_return"}
                        else float(hit.get("cost") or hit.get("price") or 0)
                    ),
                }
            enriched.append(ln)
        llm["lines"] = enriched
        llm["warnings"] = _warnings(llm["doc_type"], llm["partner"], llm["lines"], text)
        llm["ok"] = True
        llm["text"] = text
        llm["fallback_rules"] = rule
        return llm
    rule["ok"] = True
    rule["text"] = text
    if prefer_llm:
        client = OmlxClient(cfg)
        ok, msg = client.healthy()
        rule["llm_status"] = msg if ok else f"未用大脑（{msg}），已用规则解析"
    return rule


def create_draft_from_intent(
    text: str,
    cfg: dict[str, Any],
    *,
    user: str,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    from .erp_rbac import require_doc_write

    parsed = parse_intent(text, cfg)
    if not parsed.get("ok"):
        return parsed
    ov = overrides if isinstance(overrides, dict) else {}
    dtype = str(ov.get("doc_type") or parsed.get("doc_type") or "so")
    denied = require_doc_write(user, dtype)
    if denied:
        return denied
    partner = str(ov.get("partner") or parsed.get("partner") or "").strip()
    warehouse = str(ov.get("warehouse") or parsed.get("warehouse") or "默认仓").strip() or "默认仓"
    note = str(ov.get("note") or parsed.get("note") or "").strip()
    lines_in = ov.get("lines") if isinstance(ov.get("lines"), list) else parsed.get("lines") or []
    lines = []
    for ln in lines_in:
        if not isinstance(ln, dict):
            continue
        pname = str(ln.get("product_name") or ln.get("name") or "").strip()
        qty = float(ln.get("qty") or 0)
        if not pname or qty <= 0:
            continue
        lines.append(
            {
                "sku": str(ln.get("sku") or pname),
                "product_name": pname,
                "qty": qty,
                "price": float(ln.get("price") or 0),
            }
        )
    if not lines:
        return {"ok": False, "error": "没有可用明细，无法生成草稿", "draft": parsed}
    store = ErpStore(cfg)
    doc = store.create_document(
        dtype,
        partner_name=partner,
        warehouse=warehouse,
        remark=note,
        created_by=user,
        lines=lines,
    )
    return {
        "ok": True,
        "doc": doc,
        "draft": parsed,
        "user": user,
        "message": f"已生成{DOC_LABELS.get(dtype, dtype)}草稿 {doc.get('doc_no')}",
    }
