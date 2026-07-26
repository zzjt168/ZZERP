"""管家婆同款单据编号（SSOT）。

规则（与网页版截图一致，例：XSDD2607230012）：
  {前缀}{业务日期YYMMDD}{流水号4位}

- XSDD = 销售订单
- 260723 = 2026-07-23
- 0012 = 当日该类单据第 12 张（每日清零、按单据类型分别流水）

前缀表来自海南润邦实际开单习惯；可在 config.erp.doc_prefix 覆盖。
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

DOC_PREFIX: dict[str, str] = {
    "po": "JHDD",
    "inbound": "JHD",
    "so": "XSDD",
    "outbound": "XSD",
    "receipt": "SKD",
    "payment": "FKD",
    "purchase_return": "JHTD",
    "sales_return": "XSTH",
    "stock_transfer": "YCD",
    "stock_check": "PDD",
    "stock_adjust": "KCTZ",
    "other_in": "QTRK",
    "other_out": "QTCK",
    "other_expense": "FYD",
    "other_income": "SRD",
    "voucher": "KJPZ",
    "transfer": "ZZD",
    "acct_adjust": "ZHTZ",
    "opening_stock": "QCKC",
    "opening_ar": "QCYS",
    "opening_ap": "QCYF",
}

DOC_PREFIX_TITLE: dict[str, str] = {
    "XSDD": "销售订单",
    "XSD": "销售单",
    "JHDD": "进货订单",
    "JHD": "进货单",
    "SKD": "收款单",
    "FKD": "付款单",
    "JHTD": "进货退货单",
    "XSTH": "销售退货单",
    "YCD": "移仓单",
    "PDD": "盘点单",
    "KCTZ": "库存调整单",
    "QTRK": "其他入库单",
    "QTCK": "其他出库单",
    "FYD": "其他费用单",
    "KJPZ": "会计凭证",
}

_DOCNO_RE = re.compile(r"^([A-Z]+)(\d{6})(\d{4})$")


def prefixes_from_cfg(cfg: dict[str, Any] | None = None) -> dict[str, str]:
    out = dict(DOC_PREFIX)
    overlay = ((cfg or {}).get("erp") or {}).get("doc_prefix") or {}
    if isinstance(overlay, dict):
        for k, v in overlay.items():
            if isinstance(v, str) and v.strip():
                out[str(k)] = v.strip().upper()
    return out


def to_yymmdd(day: str | date | datetime | None = None) -> str:
    """业务日期 → YYMMDD（管家婆网页版）。"""
    if day is None:
        return date.today().strftime("%y%m%d")
    if isinstance(day, datetime):
        return day.strftime("%y%m%d")
    if isinstance(day, date):
        return day.strftime("%y%m%d")
    s = str(day).strip().replace("/", "-")
    if re.fullmatch(r"\d{6}", s):
        return s
    if re.fullmatch(r"\d{8}", s):
        return s[2:]
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").strftime("%y%m%d")
    except ValueError:
        return date.today().strftime("%y%m%d")


def format_doc_no(prefix: str, yymmdd: str, seq: int) -> str:
    return f"{prefix}{yymmdd}{seq:04d}"


def parse_doc_no(doc_no: str) -> dict[str, Any] | None:
    m = _DOCNO_RE.match(str(doc_no or "").strip().upper())
    if not m:
        return None
    prefix, yymmdd, seq = m.group(1), m.group(2), int(m.group(3))
    return {
        "prefix": prefix,
        "yymmdd": yymmdd,
        "seq": seq,
        "title": DOC_PREFIX_TITLE.get(prefix, ""),
    }


def next_seq_from_last(last_doc_no: str | None, prefix: str, yymmdd: str) -> int:
    parsed = parse_doc_no(last_doc_no or "")
    if not parsed:
        return 1
    if parsed["prefix"] == prefix and parsed["yymmdd"] == yymmdd:
        return int(parsed["seq"]) + 1
    return 1


def explain_example(doc_type: str, day: str | None = None, seq: int = 12) -> str:
    prefix = DOC_PREFIX.get(doc_type, "XX")
    y = to_yymmdd(day)
    no = format_doc_no(prefix, y, seq)
    title = DOC_PREFIX_TITLE.get(prefix, doc_type)
    return f"{no} = {prefix}（{title}） + {y}（业务日） + {seq:04d}（当日流水）"
