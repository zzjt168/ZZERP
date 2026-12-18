"""模型/服务提供方注册表。

ZZHarness 不绑定任何特定模型或推理引擎。任何 OpenAI 兼容端点（oMLX、llama.cpp、
vLLM、云端 API）都可通过 `data/zzharness/providers.json` 注册。

默认提供方（文件不存在时使用）：
  - omlx  : openai-compatible  http://127.0.0.1:18080  role=local-inference
  - erp   : tcp                 127.0.0.1:8765          role=erp
"""
from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request

from . import config

DEFAULT_PROVIDERS = [
    {
        "id": "omlx",
        "kind": "openai-compatible",
        "base_url": "http://127.0.0.1:18080",
        "api_key_env": "OMLX_API_KEY",
        "api_key_default": "sk-omlx-local-coder",
        "role": "local-inference",
        "service_label": "local.qwen3.coder.omlx",
        "required": True,
        "enabled": True,
    },
    {
        "id": "erp",
        "kind": "tcp",
        "host": "127.0.0.1",
        "port": 8765,
        "role": "erp",
        "required": True,
        "enabled": True,
    },
]


def load_providers() -> list[dict]:
    p = config.providers_file()
    if p.exists():
        try:
            raw = json.loads(p.read_text())
            items = raw.get("providers", raw) if isinstance(raw, dict) else raw
            if isinstance(items, list):
                return items
        except Exception:  # noqa: BLE001
            pass
    return [dict(x) for x in DEFAULT_PROVIDERS]


def save_default_providers(force: bool = False) -> bool:
    p = config.providers_file()
    if p.exists() and not force:
        return False
    p.write_text(json.dumps({"providers": DEFAULT_PROVIDERS}, ensure_ascii=False, indent=2))
    return True


def service_defs() -> list[dict]:
    return [p for p in load_providers() if p.get("service_label")]


def label_for_provider(provider_id: str) -> str | None:
    for p in load_providers():
        if p.get("id") == provider_id:
            return p.get("service_label")
    return None


def _api_key(p: dict) -> str:
    env = p.get("api_key_env")
    if env and os.environ.get(env):
        return os.environ[env]
    return p.get("api_key_default", "")


def http_json(url: str, timeout: float = 6.0, headers: dict | None = None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def check_provider(p: dict, timeout: float = 6.0) -> dict:
    """真实探测单个提供方，不假设任何特定实现。"""
    out = {
        "id": p.get("id"),
        "kind": p.get("kind"),
        "role": p.get("role"),
        "required": bool(p.get("required", False)),
        "enabled": bool(p.get("enabled", True)),
        "reachable": False,
        "error": None,
        "detail": {},
    }
    if not out["enabled"]:
        return out

    kind = p.get("kind")
    try:
        if kind == "openai-compatible":
            base = str(p.get("base_url", "")).rstrip("/")
            headers = {}
            key = _api_key(p)
            if key:
                headers["Authorization"] = f"Bearer {key}"
            d = http_json(f"{base}/v1/models", timeout=timeout, headers=headers)
            out["reachable"] = True
            out["detail"]["models"] = [
                {"id": m.get("id"), "max_model_len": m.get("max_model_len")}
                for m in d.get("data", [])
            ]
            # 可选：引擎池健康信息（存在就记录，不存在也不影响）
            try:
                h = http_json(f"{base}/health", timeout=min(timeout, 4.0))
                ep = h.get("engine_pool") or {}
                if ep:
                    out["detail"]["engine"] = {
                        "model_count": ep.get("model_count"),
                        "loaded_count": ep.get("loaded_count"),
                        "current_model_memory_gb": round(
                            (ep.get("current_model_memory") or 0) / 1024**3, 1
                        ),
                        "ceiling_gb": round((ep.get("final_ceiling") or 0) / 1024**3, 1),
                        "default_model": h.get("default_model"),
                        "pid": h.get("pid"),
                    }
            except Exception:  # noqa: BLE001
                pass
        elif kind == "tcp":
            host = p.get("host", "127.0.0.1")
            port = int(p.get("port", 0))
            with socket.create_connection((host, port), timeout=timeout):
                out["reachable"] = True
            out["detail"] = {"host": host, "port": port}
        elif kind == "http":
            url = p.get("url")
            req = urllib.request.Request(url, headers={})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out["reachable"] = 200 <= r.status < 400
                out["detail"] = {"url": url, "status": r.status}
        else:
            out["error"] = f"不支持的 provider kind: {kind}"
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
    return out
