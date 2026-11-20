"""Shared HMAC helpers for ops API tests (demo credentials only)."""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from zzgate.api.auth import (
    DEMO_API_KEY,
    DEMO_API_SECRET,
    build_canonical,
    clear_nonce_cache,
    sign_canonical,
)


def signed_headers(
    method: str,
    path_with_query: str,
    *,
    body: bytes = b"",
    request_id: str | None = None,
) -> dict[str, str]:
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canonical = build_canonical(
        timestamp=ts,
        nonce=nonce,
        method=method,
        path_with_query=path_with_query,
        body=body,
    )
    return {
        "Api-Key": DEMO_API_KEY,
        "Timestamp": ts,
        "Nonce": nonce,
        "Signature": sign_canonical(DEMO_API_SECRET, canonical),
        "X-Request-ID": request_id or f"ops-{nonce[:8]}",
    }


def signed_json_post(
    path: str,
    payload: dict[str, Any],
    *,
    request_id: str | None = None,
) -> tuple[bytes, dict[str, str]]:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    headers = signed_headers("POST", path, body=body, request_id=request_id)
    headers["Content-Type"] = "application/json"
    return body, headers


def signed_json_patch(
    path: str,
    payload: dict[str, Any],
    *,
    request_id: str | None = None,
) -> tuple[bytes, dict[str, str]]:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    headers = signed_headers("PATCH", path, body=body, request_id=request_id)
    headers["Content-Type"] = "application/json"
    return body, headers


def reset_auth() -> None:
    clear_nonce_cache()
