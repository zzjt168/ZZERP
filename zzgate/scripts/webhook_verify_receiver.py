#!/usr/bin/env python3
"""Webhook 客户验签联调：HMAC 示例 + 本地 mock receiver（必做包 I）。

验签材料与网关一致：``timestamp\\nnonce\\nevent\\nbody`` → HMAC-SHA256 hex。
仅使用占位密钥（demo-webhook-secret），禁止填真实密钥。

用法：
  # 1) 起本地 mock receiver（默认 :8766）
  python scripts/webhook_verify_receiver.py serve --port 8766

  # 2) 另开终端：用演示签名 POST 一发（自检）
  python scripts/webhook_verify_receiver.py send --url http://127.0.0.1:8766/hook

  # 3) 仅本地验签函数演示（不启 HTTP）
  python scripts/webhook_verify_receiver.py demo
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zzgate.services.webhook import (  # noqa: E402
    HEADER_EVENT,
    HEADER_NONCE,
    HEADER_SIGNATURE,
    HEADER_TIMESTAMP,
    build_signed_headers,
    sign_payload,
    verify_webhook_signature,
)

DEMO_SECRET = "demo-webhook-secret"
DEMO_API_KEY = "demo-api-key"


def _demo_body() -> bytes:
    return json.dumps(
        {
            "event": "stock.low",
            "tenant_id": "00000000-0000-4000-8000-000000000001",
            "delivery_id": "demo-delivery-not-real",
            "occurred_at": "2026-11-19T00:00:00Z",
            "data": {"sku_code": "SKU-1001", "qty_on_hand": 1, "safety_qty": 10},
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")


def cmd_demo(_: argparse.Namespace) -> int:
    body = _demo_body()
    ts = "2026-11-19T00:00:00Z"
    nonce = "demo-nonce-001"
    event = "stock.low"
    sig = sign_payload(
        secret=DEMO_SECRET,
        timestamp=ts,
        nonce=nonce,
        event=event,
        body=body,
    )
    ok = verify_webhook_signature(
        secret=DEMO_SECRET,
        timestamp=ts,
        nonce=nonce,
        event=event,
        body=body,
        signature=sig,
    )
    bad = verify_webhook_signature(
        secret=DEMO_SECRET,
        timestamp=ts,
        nonce=nonce,
        event=event,
        body=body,
        signature="0" * 64,
    )
    out = {
        "algorithm": "HMAC-SHA256",
        "material": "timestamp\\nnonce\\nevent\\nbody",
        "headers": {
            HEADER_TIMESTAMP: ts,
            HEADER_NONCE: nonce,
            HEADER_EVENT: event,
            HEADER_SIGNATURE: sig,
        },
        "verify_ok": ok,
        "verify_bad_rejected": not bad,
        "secret": DEMO_SECRET,
        "note": "placeholder secret only — never use production keys here",
    }
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    return 0 if ok and not bad else 1


class _Receiver(BaseHTTPRequestHandler):
    secret: str = DEMO_SECRET
    received: list[dict[str, Any]] = []

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        sys.stderr.write("receiver: " + (fmt % args) + "\n")

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        ts = self.headers.get(HEADER_TIMESTAMP) or ""
        nonce = self.headers.get(HEADER_NONCE) or ""
        event = self.headers.get(HEADER_EVENT) or ""
        sig = self.headers.get(HEADER_SIGNATURE) or ""
        ok = verify_webhook_signature(
            secret=self.secret,
            timestamp=ts,
            nonce=nonce,
            event=event,
            body=body,
            signature=sig,
        )
        rec = {
            "path": self.path,
            "ok": ok,
            "event": event,
            "bytes": len(body),
            "signature_prefix": (sig[:12] + "…") if sig else "",
        }
        self.received.append(rec)
        payload = {"accepted": ok, "message": "ok" if ok else "bad signature"}
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200 if ok else 401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def cmd_serve(args: argparse.Namespace) -> int:
    _Receiver.secret = args.secret
    _Receiver.received = []
    server = HTTPServer((args.host, args.port), _Receiver)
    sys.stderr.write(
        f"mock webhook receiver on http://{args.host}:{args.port}/hook "
        f"(secret={args.secret!r})\n"
    )
    if args.timeout and args.timeout > 0:
        timer = threading.Timer(args.timeout, server.shutdown)
        timer.daemon = True
        timer.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    sys.stdout.write(
        json.dumps({"received": _Receiver.received}, ensure_ascii=False, indent=2) + "\n"
    )
    return 0


def cmd_send(args: argparse.Namespace) -> int:
    import urllib.error
    import urllib.request

    body = _demo_body()
    headers = build_signed_headers(
        secret=args.secret,
        event="stock.low",
        body=body,
        api_key=DEMO_API_KEY,
    )
    req = urllib.request.Request(args.url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310
            text = resp.read().decode("utf-8", errors="replace")
            code = int(resp.status)
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
        code = int(exc.code)
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"send failed: {exc}\n")
        return 1
    sys.stdout.write(json.dumps({"status": code, "body": text}, ensure_ascii=False) + "\n")
    return 0 if 200 <= code < 300 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ZZGate webhook HMAC verify + mock receiver")
    sub = parser.add_subparsers(dest="command", required=True)

    p_demo = sub.add_parser("demo", help="本地验签演示（不启 HTTP）")
    p_demo.set_defaults(func=cmd_demo)

    p_serve = sub.add_parser("serve", help="启动本地 mock receiver")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8766)
    p_serve.add_argument("--secret", default=DEMO_SECRET)
    p_serve.add_argument("--timeout", type=float, default=0, help="秒后自动停；0=一直跑")
    p_serve.set_defaults(func=cmd_serve)

    p_send = sub.add_parser("send", help="向 receiver 发一发演示 Webhook")
    p_send.add_argument("--url", default="http://127.0.0.1:8766/hook")
    p_send.add_argument("--secret", default=DEMO_SECRET)
    p_send.set_defaults(func=cmd_send)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
