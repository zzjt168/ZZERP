"""单一 OpenAI 兼容本地 LLM 客户端（llama-swap 网关优先 → Unsloth → 可选 oMLX）。

端口约定（本机 2026-12-09 实测）：
- 统一网关（计划）: http://127.0.0.1:18080/v1  （避让 ERP :8080 反代）
- Unsloth / Qwen4:  http://127.0.0.1:1234/v1   （当前主力，已常驻）
- oMLX（可选回退）: http://127.0.0.1:8000/v1   （本机 :8000 现为 zzgate，默认关闭）

环境变量（均可覆盖 config.json → llm）：
- ZZERP_LLM_BASE_URL
- ZZERP_LLM_API_KEY
- ZZERP_LLM_MODEL
- ZZERP_LLM_PREFER   逗号分隔：gateway,unsloth[,omlx]
"""
from __future__ import annotations

import json
import os
from glob import glob
from pathlib import Path
from typing import Any

import requests

DEFAULT_GATEWAY_URL = "http://127.0.0.1:18080/v1"
DEFAULT_UNSLOTH_URL = "http://127.0.0.1:1234/v1"
DEFAULT_OMLX_URL = "http://127.0.0.1:8000/v1"
DEFAULT_MODEL = "Qwen4-35B-A3B-UD-Q8_K_XL-00001-of-00002"
DEFAULT_KEY_GLOB = "~/.unsloth/studio/auth/.cli_api_key_cli_*"


def _read_key_file(pattern: str) -> str:
    paths = sorted(glob(os.path.expanduser(pattern)))
    for p in paths:
        try:
            text = Path(p).read_text(encoding="utf-8").strip()
            if text:
                return "".join(text.split())
        except OSError:
            continue
    return ""


def _normalize_url(url: str) -> str:
    return (url or "").strip().rstrip("/")


class LocalLlmClient:
    """OpenAI-compatible client with gateway → Unsloth fallback."""

    def __init__(self, cfg: dict[str, Any]) -> None:
        llm = cfg.get("llm") or {}
        self.cfg_llm = llm

        env_prefer = (os.environ.get("ZZERP_LLM_PREFER") or "").strip()
        if env_prefer:
            prefer = [x.strip().lower() for x in env_prefer.split(",") if x.strip()]
        else:
            raw = llm.get("prefer_order") or llm.get("prefer") or ["gateway", "unsloth"]
            prefer = [str(x).strip().lower() for x in raw if str(x).strip()]
        if not prefer:
            prefer = ["gateway", "unsloth"]
        # oMLX only when explicitly listed or enable_omlx_fallback
        if "omlx" not in prefer and llm.get("enable_omlx_fallback"):
            prefer = list(prefer) + ["omlx"]
        self.prefer_order = prefer

        self.gateway_url = _normalize_url(
            os.environ.get("ZZERP_LLM_GATEWAY_URL")
            or llm.get("gateway_url")
            or DEFAULT_GATEWAY_URL
        )
        self.unsloth_url = _normalize_url(
            llm.get("unsloth_base_url") or DEFAULT_UNSLOTH_URL
        )
        self.omlx_url = _normalize_url(
            llm.get("omlx_base_url") or DEFAULT_OMLX_URL
        )

        configured = _normalize_url(
            os.environ.get("ZZERP_LLM_BASE_URL") or llm.get("base_url") or ""
        )
        # 默认指向网关；若配置仍写死旧 oMLX :8000，改写为网关以免误打 zzgate
        if not configured or configured.rstrip("/") == DEFAULT_OMLX_URL.rstrip("/"):
            configured = self.gateway_url
        self.configured_base_url = configured

        self.api_key = (
            (os.environ.get("ZZERP_LLM_API_KEY") or "").strip()
            or str(llm.get("api_key") or "").strip()
        )
        if not self.api_key or self.api_key in {"CHANGE_ME", "123456", "local"}:
            key_glob = llm.get("api_key_file_glob") or DEFAULT_KEY_GLOB
            self.api_key = _read_key_file(str(key_glob)) or "local-dev"
        self.model = (
            (os.environ.get("ZZERP_LLM_MODEL") or "").strip()
            or llm.get("model")
            or DEFAULT_MODEL
        )
        if self.model in {
            "auto",
            "Qwen3.5-VL-122B-A10B-4bit-MLX-CRACK-X",
        }:
            self.model = DEFAULT_MODEL
        self.timeout = int(llm.get("timeout_sec") or 180)
        self.temperature = float(llm.get("temperature") or 0.2)
        self._active_url: str | None = None

    def _named_urls(self) -> list[tuple[str, str]]:
        mapping = {
            "gateway": self.gateway_url,
            "unsloth": self.unsloth_url,
            "omlx": self.omlx_url,
        }
        out: list[tuple[str, str]] = []
        seen: set[str] = set()
        # 若用户显式设了非默认 base_url，把它插到最前（标签 gateway）
        if self.configured_base_url and self.configured_base_url not in {
            self.gateway_url,
            self.unsloth_url,
            self.omlx_url,
        }:
            out.append(("custom", self.configured_base_url))
            seen.add(self.configured_base_url)
        for name in self.prefer_order:
            url = mapping.get(name)
            if not url or url in seen:
                continue
            out.append((name, url))
            seen.add(url)
        # 兼容：config fallback_base_urls
        for extra in llm_list(self.cfg_llm.get("fallback_base_urls")):
            u = _normalize_url(extra)
            if u and u not in seen:
                out.append(("fallback", u))
                seen.add(u)
        return out

    @property
    def base_url(self) -> str:
        return self._active_url or self.configured_base_url or self.gateway_url

    def healthy(self) -> tuple[bool, str]:
        preferred = self.model if self.model and self.model != "auto" else ""
        errors: list[str] = []
        for name, url in self._named_urls():
            ok, detail = self._probe(url, preferred)
            if ok:
                self._active_url = url
                return True, f"{detail} · via {name}({url})"
            errors.append(f"{name}:{detail}")
        self._active_url = None
        joined = "；".join(errors[:3]) if errors else "无候选上游"
        if "Connection refused" in joined or "Errno 61" in joined:
            return False, f"本地大脑未开机（{joined}）"
        return False, joined[:160]

    def _probe(self, base_url: str, preferred: str) -> tuple[bool, str]:
        root = base_url
        if root.endswith("/v1"):
            root = root[:-3]
        try:
            r = requests.get(f"{root}/health", timeout=3)
            if r.status_code < 400:
                data: dict[str, Any] = {}
                try:
                    data = r.json()
                except Exception:  # noqa: BLE001
                    data = {}
                default = data.get("default_model") or ""
                loaded = ((data.get("engine_pool") or {}).get("loaded_count"))
                show = preferred or default or "已连接"
                return True, f"{show}" + (f" · 已载入{loaded}" if loaded is not None else "")
        except Exception:  # noqa: BLE001
            pass

        try:
            r = requests.get(
                f"{base_url}/models",
                headers=self._headers(),
                timeout=5,
            )
            if r.status_code == 401:
                return False, "API Key 不对"
            if r.status_code >= 400:
                return False, f"HTTP {r.status_code}"
            models = self._parse_models(r.json())
            if preferred and preferred in models:
                return True, preferred
            if not models:
                return True, "服务在线（暂无模型，将用规则兜底）"
            return True, preferred or models[0]
        except Exception as e:  # noqa: BLE001
            s = str(e)
            if "Connection refused" in s or "Errno 61" in s:
                return False, "连接拒绝"
            if "Max retries" in s or "NewConnectionError" in s:
                return False, "连不上"
            if len(s) > 80:
                s = s[:70] + "…"
            return False, s

    def resolve_model(self) -> str:
        if self.model and self.model != "auto":
            return self.model
        r = requests.get(
            f"{self.base_url}/models",
            headers=self._headers(),
            timeout=10,
        )
        r.raise_for_status()
        models = self._parse_models(r.json())
        if not models:
            raise RuntimeError("本地 LLM 未返回可用模型，请先加载 Qwen / 检查网关")
        return models[0]

    def chat(self, system: str, user: str) -> str:
        if not self._active_url:
            ok, msg = self.healthy()
            if not ok:
                raise RuntimeError(f"本地 LLM 不可用：{msg}")
        model = self.resolve_model()
        payload = {
            "model": model,
            "temperature": self.temperature,
            "max_tokens": int(self.cfg_llm.get("max_tokens") or 512),
            # Qwen4 默认 thinking 会拖垮短超时（线上反向隧道常用 15–20s）
            "chat_template_kwargs": {"enable_thinking": False},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        r = requests.post(
            f"{self.base_url}/chat/completions",
            headers=self._headers(),
            json=payload,
            timeout=self.timeout,
        )
        if r.status_code >= 400:
            raise RuntimeError(f"本地 LLM 调用失败 HTTP {r.status_code}: {r.text[:400]}")
        data = r.json()
        try:
            return data["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"本地 LLM 返回格式异常: {data}") from e

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _parse_models(data: Any) -> list[str]:
        items = data.get("data") if isinstance(data, dict) else None
        if not isinstance(items, list):
            return []
        out = []
        for it in items:
            if isinstance(it, dict) and it.get("id"):
                out.append(str(it["id"]))
            elif isinstance(it, str):
                out.append(it)
        return out


def llm_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(x) for x in value]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def extract_json_block(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        lines = [ln for ln in lines if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for start_char, end_char in (("[", "]"), ("{", "}")):
        i = text.find(start_char)
        j = text.rfind(end_char)
        if i >= 0 and j > i:
            try:
                return json.loads(text[i : j + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("无法从模型输出解析 JSON")


# 兼容旧名
OmlxClient = LocalLlmClient
