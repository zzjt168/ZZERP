"""单据附件元数据只读（运单号 / 文件名，无二进制）· 必做包 Q。

仅返回元数据字段：filename / content_type / size_bytes / uploaded_at / attachment_id。
禁止返回 content / base64 / bytes / 本地路径明文。旁路只读。
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Iterable

# 允许回传的元数据键；其余（尤其二进制）一律丢弃
_META_KEYS = (
    "attachment_id",
    "filename",
    "content_type",
    "size_bytes",
    "uploaded_at",
    "sha256",
    "note",
)

_FORBIDDEN_KEYS = frozenset(
    {
        "content",
        "content_base64",
        "base64",
        "bytes",
        "data",
        "body",
        "file_bytes",
        "blob",
        "path",
        "local_path",
        "filepath",
        "url",
        "download_url",
    }
)


def sanitize_attachment_meta(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    """Strip binary / path fields; keep only safe metadata."""
    if not isinstance(raw, dict):
        return None
    out: dict[str, Any] = {}
    for key in _META_KEYS:
        if key not in raw:
            continue
        val = raw[key]
        if key == "size_bytes" and val is not None:
            try:
                out[key] = int(val)
            except (TypeError, ValueError):
                continue
        else:
            out[key] = val
    # explicitly drop forbidden even if someone stuffed them into note
    for bad in _FORBIDDEN_KEYS:
        out.pop(bad, None)
    if not out.get("filename") and not out.get("attachment_id"):
        return None
    return out


def attachments_from_order(order: dict[str, Any] | None) -> dict[str, Any]:
    """Extract waybill + sanitized attachment list from one order row."""
    if not order:
        return {
            "doc_no": None,
            "doc_id": None,
            "waybill_no": "",
            "attachments": [],
            "count": 0,
            "has_binary": False,
        }
    raw_list = order.get("attachments") or []
    cleaned: list[dict[str, Any]] = []
    if isinstance(raw_list, list):
        for item in raw_list:
            meta = sanitize_attachment_meta(item if isinstance(item, dict) else None)
            if meta:
                cleaned.append(meta)
    waybill = str(order.get("waybill_no") or "").strip()
    return {
        "doc_no": order.get("doc_no"),
        "doc_id": order.get("doc_id"),
        "doc_type": order.get("doc_type"),
        "biz_date": order.get("biz_date"),
        "partner_code": order.get("partner_code"),
        "waybill_no": waybill,
        "attachments": cleaned,
        "count": len(cleaned),
        "has_binary": False,
        "deleted_at": order.get("deleted_at"),
    }


def list_attachment_index(
    orders: Iterable[dict[str, Any]],
    *,
    doc_no: str | None = None,
    partner_code: str | None = None,
    has_waybill: bool | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    """Index of docs that have waybill and/or attachment metadata (no binary)."""
    items: list[dict[str, Any]] = []
    for order in orders:
        if doc_no and str(order.get("doc_no") or "") != doc_no:
            continue
        if partner_code and str(order.get("partner_code") or "") != partner_code:
            continue
        payload = attachments_from_order(order)
        if has_waybill is True and not payload["waybill_no"]:
            continue
        if has_waybill is False and payload["waybill_no"]:
            continue
        # skip docs with neither waybill nor attachments unless explicitly filtered by doc_no
        if not doc_no and not payload["waybill_no"] and not payload["attachments"]:
            continue
        items.append(
            {
                "doc_no": payload["doc_no"],
                "doc_id": payload["doc_id"],
                "doc_type": payload.get("doc_type"),
                "biz_date": payload.get("biz_date"),
                "partner_code": payload.get("partner_code"),
                "waybill_no": payload["waybill_no"],
                "attachment_count": payload["count"],
                "filenames": [a.get("filename") for a in payload["attachments"]],
            }
        )
    items.sort(key=lambda r: str(r.get("doc_no") or ""))
    clipped = items[: max(1, min(int(limit), 500))]
    return {
        "items": clipped,
        "count": len(clipped),
        "has_binary": False,
        "note": "metadata only; no binary content",
    }


def clone_order_without_binary(order: dict[str, Any]) -> dict[str, Any]:
    """Deep-copy order and replace attachments with sanitized metadata."""
    out = deepcopy(order)
    meta = attachments_from_order(out)
    out["waybill_no"] = meta["waybill_no"]
    out["attachments"] = meta["attachments"]
    for bad in _FORBIDDEN_KEYS:
        out.pop(bad, None)
    return out


__all__ = [
    "attachments_from_order",
    "clone_order_without_binary",
    "list_attachment_index",
    "sanitize_attachment_meta",
]
