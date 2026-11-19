"""错误码中文目录：加载机器可读 JSON + 查询（必做包 I）。

覆盖 ``ErrorCode`` 规范码与鉴权运行时 code（1001–1007 / 42900）。
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from zzgate.api.errors import ErrorCode, _HTTP_BY_CODE

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_CATALOG = _ROOT / "examples" / "error_codes.json"


def catalog_path() -> Path:
    return _DEFAULT_CATALOG


@lru_cache(maxsize=2)
def load_error_catalog(path: str | None = None) -> dict[str, Any]:
    p = Path(path) if path else _DEFAULT_CATALOG
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "codes" not in data:
        raise ValueError(f"error catalog must have codes[]: {p}")
    return data


def reload_error_catalog(path: str | None = None) -> dict[str, Any]:
    load_error_catalog.cache_clear()
    return load_error_catalog(path)


def list_error_codes(
    *,
    category: str | None = None,
    q: str | None = None,
) -> list[dict[str, Any]]:
    catalog = load_error_catalog()
    rows = list(catalog.get("codes") or [])
    if category:
        rows = [r for r in rows if str(r.get("category") or "") == category]
    if q:
        needle = q.lower()
        rows = [
            r
            for r in rows
            if needle in str(r.get("name") or "").lower()
            or needle in str(r.get("zh") or "").lower()
            or needle in str(r.get("en") or "").lower()
            or needle in str(r.get("code") or "")
        ]
    return rows


def get_error_code(code: int) -> dict[str, Any] | None:
    for row in list_error_codes():
        if int(row.get("code")) == int(code):
            return dict(row)
    return None


def assert_catalog_covers_error_code_class() -> list[int]:
    """Ensure every ErrorCode constant appears in the catalog."""
    catalog_codes = {int(r["code"]) for r in list_error_codes()}
    missing: list[int] = []
    for name in dir(ErrorCode):
        if name.startswith("_"):
            continue
        val = getattr(ErrorCode, name)
        if isinstance(val, int) and val not in catalog_codes:
            missing.append(val)
    return missing


def assert_catalog_covers_runtime_auth_codes() -> list[int]:
    """鉴权 / 限流 / scopes / 日配额运行时信封 code。"""
    required = {1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008, 1009, 42900, 42901}
    catalog_codes = {int(r["code"]) for r in list_error_codes()}
    return sorted(required - catalog_codes)


def catalog_meta() -> dict[str, Any]:
    catalog = load_error_catalog()
    meta = dict(catalog.get("_meta") or {})
    meta["count"] = len(catalog.get("codes") or [])
    meta["http_by_code_keys"] = sorted(_HTTP_BY_CODE.keys())
    return meta


__all__ = [
    "assert_catalog_covers_error_code_class",
    "assert_catalog_covers_runtime_auth_codes",
    "catalog_meta",
    "catalog_path",
    "get_error_code",
    "list_error_codes",
    "load_error_catalog",
    "reload_error_catalog",
]
