"""HMAC-SHA256 signing helpers for mini-program / external callers (tech doc §6).

Canonical string (UTF-8, newline-joined)::

    {timestamp}\\n{nonce}\\n{METHOD}\\n{path_with_query}\\n{body_sha256_hex}

Headers: ``Api-Key`` / ``Timestamp`` / ``Nonce`` / ``Signature``.

Placeholders only — never commit real secrets.
"""

from __future__ import annotations

import hashlib
import hmac
import time
import uuid
from dataclasses import dataclass
from typing import Mapping
from urllib.parse import urlencode


def body_sha256_hex(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def canonical_string(
    *,
    timestamp: str,
    nonce: str,
    method: str,
    path_with_query: str,
    body: bytes = b"",
) -> str:
    return "\n".join(
        [
            timestamp.strip(),
            nonce.strip(),
            method.upper(),
            path_with_query,
            body_sha256_hex(body),
        ]
    )


def sign_hex(secret: str, canonical: str) -> str:
    return hmac.new(
        secret.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def build_path_with_query(path: str, params: Mapping[str, object] | None = None) -> str:
    """Build path?query; omit None/empty; stable key order for signing."""
    base = path if path.startswith("/") else f"/{path}"
    if not params:
        return base
    pairs: list[tuple[str, str]] = []
    for key in sorted(params.keys()):
        val = params[key]
        if val is None:
            continue
        pairs.append((str(key), str(val)))
    if not pairs:
        return base
    return f"{base}?{urlencode(pairs)}"


@dataclass(frozen=True)
class HmacSigner:
    """Reusable signer with placeholder demo defaults overridden by caller."""

    api_key: str
    api_secret: str

    def headers(
        self,
        method: str,
        path_with_query: str,
        *,
        body: bytes = b"",
        request_id: str | None = None,
        timestamp: str | None = None,
        nonce: str | None = None,
    ) -> dict[str, str]:
        ts = timestamp if timestamp is not None else str(int(time.time()))
        n = nonce if nonce is not None else uuid.uuid4().hex
        canon = canonical_string(
            timestamp=ts,
            nonce=n,
            method=method,
            path_with_query=path_with_query,
            body=body,
        )
        rid = request_id or f"mp-{n[:8]}"
        return {
            "Api-Key": self.api_key,
            "Timestamp": ts,
            "Nonce": n,
            "Signature": sign_hex(self.api_secret, canon),
            "X-Request-ID": rid,
        }


def build_signed_headers(
    *,
    api_key: str,
    api_secret: str,
    method: str,
    path_with_query: str,
    body: bytes = b"",
    request_id: str | None = None,
) -> dict[str, str]:
    return HmacSigner(api_key=api_key, api_secret=api_secret).headers(
        method,
        path_with_query,
        body=body,
        request_id=request_id,
    )
