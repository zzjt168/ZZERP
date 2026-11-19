"""UDM 清洗规则（Sprint 2.2）— 七条，单测可验。

1. 金额分：元 → 整数分
2. 空值：空白串 → None；必填缺失记拒绝
3. 四种日期：YYYY-MM-DD / YYYY/MM/DD / YYYYMMDD / 带时分秒
4. UTF-8：非法字节替换，输出可编码 UTF-8
5. 去重：批内按业务键去重（保留最后一条）
6. NUMERIC：金额/数量强制为整分或 Decimal，禁止 float 残留
7. 质量计数：ok / cleaned / rejected / duplicate
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Iterable

# 金额字段约定 *_fen 或以常见金额名
_AMOUNT_HINTS = re.compile(
    r"(amount|price|cost|total|tax|balance|debit|credit|opening|closing|overdue|limit).*|"
    r".*_(fen|amt|money)$|^preprice|^total$",
    re.IGNORECASE,
)

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y%m%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%SZ",
)

REQUIRED_BY_ENTITY: dict[str, tuple[str, ...]] = {
    "md_product": ("sku_code", "name"),
    "md_partner": ("partner_code", "name", "partner_role"),
    "doc_header": ("doc_no", "doc_type", "biz_date"),
}

NATURAL_KEY_BY_ENTITY: dict[str, tuple[str, ...]] = {
    "md_product": ("sku_code",),
    "md_partner": ("partner_code",),
    "doc_header": ("doc_no", "biz_date"),
}


class CleanseReject(ValueError):
    """Row rejected into dead-letter path."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass
class QualityCounters:
    rows_in: int = 0
    rows_ok: int = 0
    rows_cleaned: int = 0
    rows_rejected: int = 0
    rows_duplicate: int = 0
    detail: dict[str, int] = field(default_factory=dict)

    def bump(self, key: str, n: int = 1) -> None:
        self.detail[key] = self.detail.get(key, 0) + n

    def as_dict(self) -> dict[str, Any]:
        return {
            "rows_in": self.rows_in,
            "rows_ok": self.rows_ok,
            "rows_cleaned": self.rows_cleaned,
            "rows_rejected": self.rows_rejected,
            "rows_duplicate": self.rows_duplicate,
            "detail": dict(self.detail),
        }


def empty_to_none(value: Any) -> Any:
    """规则 2：空值清洗。"""
    if value is None:
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


def ensure_utf8(value: Any) -> Any:
    """规则 4：保证字符串可 UTF-8 往返。"""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, str):
        return value.encode("utf-8", errors="replace").decode("utf-8")
    return value


def yuan_to_fen(value: Any) -> int | None:
    """规则 1：金额分。入参一律按「元」解释（含 int）；None 保持。"""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise CleanseReject("AMOUNT_INVALID", f"bool is not amount: {value!r}")
    try:
        dec = Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise CleanseReject("AMOUNT_INVALID", f"cannot convert to fen: {value!r}") from exc
    fen = (dec * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(fen)


def to_numeric_fen(value: Any, *, already_fen: bool = False) -> int | None:
    """规则 6：NUMERIC 整分，禁止 float 残留。"""
    if value is None or value == "":
        return None
    if already_fen:
        try:
            return int(Decimal(str(value)).to_integral_value(rounding=ROUND_HALF_UP))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise CleanseReject("NUMERIC_INVALID", f"not numeric fen: {value!r}") from exc
    return yuan_to_fen(value)


def parse_biz_date(value: Any) -> date | None:
    """规则 3：四种（及以上）日期格式 → date。"""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if text.endswith("Z") and "T" in text:
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
        except ValueError:
            pass
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    # 截断到日期部分再试
    head = text[:10]
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(head, fmt).date()
        except ValueError:
            continue
    raise CleanseReject("DATE_INVALID", f"unrecognized date: {value!r}")


def _looks_amount_field(name: str) -> bool:
    return bool(_AMOUNT_HINTS.search(name)) or name.endswith("_fen")


def cleanse_row(
    entity: str,
    row: dict[str, Any],
    *,
    amount_fields_yuan: Iterable[str] | None = None,
    amount_fields_fen: Iterable[str] | None = None,
) -> tuple[dict[str, Any], bool]:
    """清洗单行。返回 (cleaned, was_modified)。失败抛 CleanseReject。"""
    yuan_fields = set(amount_fields_yuan or ())
    fen_fields = set(amount_fields_fen or ())
    out: dict[str, Any] = {}
    modified = False

    for key, raw in row.items():
        if key.startswith("_"):
            out[key] = raw
            continue
        val = empty_to_none(raw)
        if val is not raw:
            modified = True
        val = ensure_utf8(val)
        if isinstance(raw, (str, bytes)) and val != raw:
            modified = True

        if key in yuan_fields or (
            key.endswith("_fen") and key not in fen_fields and isinstance(val, (float, str, Decimal))
        ):
            if key in yuan_fields or (
                key.endswith("_fen") and not isinstance(val, int) and val is not None
            ):
                new_val = yuan_to_fen(val) if key in yuan_fields or not isinstance(val, int) else val
                if new_val != val:
                    modified = True
                val = new_val
        elif key in fen_fields:
            new_val = to_numeric_fen(val, already_fen=True)
            if new_val != val:
                modified = True
            val = new_val
        elif key in {"biz_date", "as_of_date"} or key.endswith("_date"):
            if val is not None:
                parsed = parse_biz_date(val)
                if parsed != val:
                    modified = True
                val = parsed.isoformat() if parsed is not None else None
        elif _looks_amount_field(key) and val is not None and not isinstance(val, int):
            # 未映射却像金额且仍是 float → 升为整分（元）
            if isinstance(val, float) or (isinstance(val, str) and "." in val):
                new_val = yuan_to_fen(val)
                if new_val != val:
                    modified = True
                val = new_val

        # 规则 6：fen 字段最终必须是 int | None
        if key.endswith("_fen") and val is not None:
            if isinstance(val, float):
                val = int(Decimal(str(val)).to_integral_value(rounding=ROUND_HALF_UP))
                modified = True
            elif isinstance(val, Decimal):
                val = int(val.to_integral_value(rounding=ROUND_HALF_UP))
                modified = True
            elif not isinstance(val, int):
                val = to_numeric_fen(val, already_fen=True)
                modified = True

        out[key] = val

    required = REQUIRED_BY_ENTITY.get(entity, ())
    missing = [f for f in required if empty_to_none(out.get(f)) is None]
    if missing:
        raise CleanseReject("REQUIRED_MISSING", f"missing required fields: {', '.join(missing)}")

    return out, modified


def dedupe_rows(
    entity: str,
    rows: Iterable[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    """规则 5：批内去重，同键保留最后一条。返回 (unique_rows, duplicate_count)。"""
    keys = NATURAL_KEY_BY_ENTITY.get(entity)
    if not keys:
        material = list(rows)
        return material, 0
    seen: dict[tuple[Any, ...], dict[str, Any]] = {}
    dup = 0
    order: list[tuple[Any, ...]] = []
    for row in rows:
        nk = tuple(row.get(k) for k in keys)
        if nk in seen:
            dup += 1
        else:
            order.append(nk)
        seen[nk] = row
    return [seen[k] for k in order], dup


def cleanse_batch(
    entity: str,
    rows: Iterable[dict[str, Any]],
    *,
    amount_fields_yuan: Iterable[str] | None = None,
    amount_fields_fen: Iterable[str] | None = None,
) -> tuple[list[dict[str, Any]], list[tuple[dict[str, Any], CleanseReject]], QualityCounters]:
    """批量清洗：成功行 + 拒绝行 + 质量计数。"""
    counters = QualityCounters()
    good: list[dict[str, Any]] = []
    rejected: list[tuple[dict[str, Any], CleanseReject]] = []

    material = list(rows)
    counters.rows_in = len(material)

    for raw in material:
        try:
            cleaned, modified = cleanse_row(
                entity,
                raw,
                amount_fields_yuan=amount_fields_yuan,
                amount_fields_fen=amount_fields_fen,
            )
            good.append(cleaned)
            if modified:
                counters.rows_cleaned += 1
                counters.bump("row_modified")
        except CleanseReject as exc:
            rejected.append((raw, exc))
            counters.rows_rejected += 1
            counters.bump(exc.code)

    deduped, dup_count = dedupe_rows(entity, good)
    counters.rows_duplicate = dup_count
    counters.rows_ok = len(deduped)
    if dup_count:
        counters.bump("dedupe", dup_count)
    return deduped, rejected, counters
