#!/usr/bin/env python3
"""小程序订单查询对接示例（占位 demo 密钥，禁止用于生产）。

用法（需先起 API）::

    uvicorn zzgate.api.app:create_app --factory --host 127.0.0.1 --port 8000
    python examples/miniprogram_orders_example.py
"""

from __future__ import annotations

import os
import sys

from zzgate.clients import HmacSigner, OrdersClient, build_path_with_query
from zzgate.core.demo_credentials import DEMO_API_KEY, DEMO_API_SECRET


def main() -> int:
    base = os.environ.get("ZZ_API_BASE", "http://127.0.0.1:8000").rstrip("/")
    key = os.environ.get("ZZ_DEMO_API_KEY", DEMO_API_KEY)
    secret = os.environ.get("ZZ_DEMO_API_SECRET", DEMO_API_SECRET)

    # 1) 纯签名演示（不发起网络请求）
    path = build_path_with_query("/api/v1/orders", {"limit": 5, "partner_code": "C-001"})
    headers = HmacSigner(key, secret).headers("GET", path, request_id="mp-demo-1")
    print("signed path:", path)
    print("headers:", {k: (v if k != "Signature" else v[:16] + "…") for k, v in headers.items()})

    # 2) 列表 + 详情
    try:
        with OrdersClient(base, api_key=key, api_secret=secret) as client:
            items = client.list_items(partner_code="C-001", limit=5)
            print("list count:", len(items))
            if not items:
                print("no orders for C-001")
                return 0
            detail = client.get_order_data(items[0]["doc_no"])
            print("detail doc_no:", detail.get("doc_no"), "lines:", len(detail.get("lines") or []))
    except Exception as exc:  # noqa: BLE001 — demo script surface
        print("request failed (is API up?):", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
