"""Mini-program / external orders query client (list + detail).

Wraps ``GET /api/v1/orders`` and ``GET /api/v1/orders/{doc_ref}`` with HMAC.
Uses stdlib ``urllib`` by default; inject ``send=`` for TestClient. Demo keys only.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from zzgate.clients.hmac_sign import HmacSigner, build_path_with_query
from zzgate.core.demo_credentials import DEMO_API_KEY, DEMO_API_SECRET

# method, path_with_query, headers -> (status_code, body_bytes)
SendFn = Callable[[str, str, dict[str, str]], tuple[int, bytes]]


class OrdersClientError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None, body: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.body = body


def _urllib_send_factory(base_url: str, *, timeout: float) -> SendFn:
    root = base_url.rstrip("/")

    def _send(method: str, path_with_query: str, headers: dict[str, str]) -> tuple[int, bytes]:
        req = Request(
            root + path_with_query,
            headers=headers,
            method=method.upper(),
        )
        try:
            with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — caller-controlled base_url
                return int(resp.status), resp.read()
        except HTTPError as exc:
            return int(exc.code), exc.read() or b""
        except URLError as exc:
            raise OrdersClientError(f"request failed: {exc}") from exc

    return _send


class OrdersClient:
    """Signed orders list / detail helper for mini-program backends."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        *,
        api_key: str = DEMO_API_KEY,
        api_secret: str = DEMO_API_SECRET,
        timeout: float = 30.0,
        send: SendFn | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.signer = HmacSigner(api_key=api_key, api_secret=api_secret)
        self._send = send or _urllib_send_factory(self.base_url, timeout=timeout)

    def close(self) -> None:
        return None

    def __enter__(self) -> OrdersClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _get(self, path_with_query: str, *, request_id: str | None = None) -> dict[str, Any]:
        headers = self.signer.headers("GET", path_with_query, request_id=request_id)
        status, raw = self._send("GET", path_with_query, headers)
        try:
            payload: Any = json.loads(raw.decode("utf-8") or "null")
        except json.JSONDecodeError as exc:
            raise OrdersClientError(
                f"invalid JSON response: {exc}",
                status_code=status,
                body=raw.decode("utf-8", errors="replace"),
            ) from exc
        if status >= 400 or (isinstance(payload, dict) and payload.get("code", 0) != 0):
            message = "error"
            if isinstance(payload, dict):
                message = str(payload.get("message") or payload.get("detail") or message)
            raise OrdersClientError(message, status_code=status, body=payload)
        if not isinstance(payload, dict):
            raise OrdersClientError("response root must be object", status_code=status, body=payload)
        return payload

    def list_orders(
        self,
        *,
        doc_type: str | None = None,
        partner_code: str | None = None,
        status: str | None = None,
        limit: int = 100,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """GET /api/v1/orders — returns full gateway envelope."""
        params: dict[str, object] = {"limit": limit}
        if doc_type:
            params["doc_type"] = doc_type
        if partner_code:
            params["partner_code"] = partner_code
        if status:
            params["status"] = status
        path = build_path_with_query("/api/v1/orders", params)
        return self._get(path, request_id=request_id)

    def get_order(
        self,
        doc_ref: str,
        *,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """GET /api/v1/orders/{doc_ref} — doc_no or doc_id."""
        encoded = quote(str(doc_ref).strip(), safe="")
        path = f"/api/v1/orders/{encoded}"
        return self._get(path, request_id=request_id)

    def list_items(self, **kwargs: Any) -> list[dict[str, Any]]:
        """Convenience: return ``data.items`` from list_orders."""
        envelope = self.list_orders(**kwargs)
        data = envelope.get("data") or {}
        items = data.get("items") if isinstance(data, Mapping) else None
        return list(items or [])

    def get_order_data(self, doc_ref: str, **kwargs: Any) -> dict[str, Any]:
        """Convenience: return ``data.order`` from get_order."""
        envelope = self.get_order(doc_ref, **kwargs)
        data = envelope.get("data") or {}
        order = data.get("order") if isinstance(data, Mapping) else None
        if not isinstance(order, dict):
            raise OrdersClientError("missing data.order", body=envelope)
        return order
