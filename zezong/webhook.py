"""Webhook 骨架：单据过账 / 库存变更时推送给外部系统。

配置（erp_settings key=webhooks）：
{
  "enabled": true,
  "endpoints": [
    {"url": "https://example.com/hook", "events": ["doc.confirmed", "stock.changed"], "secret": ""}
  ]
}

当前：本机记录推送日志；URL 非空时尝试 POST JSON（失败不阻断业务）。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_webhooks(store: Any) -> dict[str, Any]:
    raw = store.get_setting("webhooks", {"enabled": False, "endpoints": []})
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:  # noqa: BLE001
            raw = {"enabled": False, "endpoints": []}
    if not isinstance(raw, dict):
        return {"enabled": False, "endpoints": []}
    return raw


def emit_event(store: Any, event: str, payload: dict[str, Any], cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or {}
    wh = load_webhooks(store)
    body = {
        "event": event,
        "at": _now(),
        "data": payload,
    }
    hub = Path(cfg.get("data_hub") or store.cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    log_dir = hub / "_系统" / "webhooks"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        (log_dir / "last_event.json").write_text(
            json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    except OSError:
        pass

    results: list[dict[str, Any]] = []
    if not wh.get("enabled"):
        return {"ok": True, "skipped": True, "reason": "webhooks_disabled", "event": event, "results": results}

    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    for ep in wh.get("endpoints") or []:
        if not isinstance(ep, dict):
            continue
        events = ep.get("events") or ["*"]
        if "*" not in events and event not in events:
            continue
        url = str(ep.get("url") or "").strip()
        if not url:
            results.append({"ok": False, "error": "empty_url"})
            continue
        req = urllib.request.Request(
            url,
            data=raw,
            headers={
                "Content-Type": "application/json",
                "X-Zezong-Event": event,
                "X-Zezong-Secret": str(ep.get("secret") or ""),
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:  # noqa: S310
                results.append({"ok": True, "url": url, "status": getattr(resp, "status", 200)})
        except urllib.error.HTTPError as e:
            results.append({"ok": False, "url": url, "error": f"http_{e.code}"})
        except Exception as e:  # noqa: BLE001
            results.append({"ok": False, "url": url, "error": str(e)[:120]})
    return {"ok": True, "event": event, "results": results}
