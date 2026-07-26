from __future__ import annotations

import json
from typing import Any

import requests


class OmlxClient:
    """OpenAI-compatible client for local oMLX (:8000)."""

    def __init__(self, cfg: dict[str, Any]) -> None:
        llm = cfg.get("llm") or {}
        self.base_url = (llm.get("base_url") or "http://127.0.0.1:8000/v1").rstrip("/")
        self.api_key = llm.get("api_key") or "123456"
        self.model = llm.get("model") or "auto"
        self.timeout = int(llm.get("timeout_sec") or 180)
        self.temperature = float(llm.get("temperature") or 0.2)

    def healthy(self) -> tuple[bool, str]:
        preferred = self.model if self.model and self.model != "auto" else ""
        # prefer /health (no model list required)
        root = self.base_url
        if root.endswith("/v1"):
            root = root[:-3]
        try:
            r = requests.get(f"{root}/health", timeout=3)
            if r.status_code < 400:
                data = {}
                try:
                    data = r.json()
                except Exception:  # noqa: BLE001
                    data = {}
                default = data.get("default_model") or ""
                loaded = ((data.get("engine_pool") or {}).get("loaded_count"))
                # 泽众智管优先显示配置的默认模型
                show = preferred or default or "已连接"
                return True, f"{show}" + (f" · 已载入{loaded}" if loaded is not None else "")
        except Exception:  # noqa: BLE001
            pass

        try:
            r = requests.get(
                f"{self.base_url}/models",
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
                return False, "本地大脑未开机"
            if "Max retries" in s or "NewConnectionError" in s:
                return False, "连不上本地大脑"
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
            raise RuntimeError("oMLX 未返回可用模型，请先手动加载模型")
        return models[0]

    def chat(self, system: str, user: str) -> str:
        model = self.resolve_model()
        payload = {
            "model": model,
            "temperature": self.temperature,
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
            raise RuntimeError(f"oMLX 调用失败 HTTP {r.status_code}: {r.text[:400]}")
        data = r.json()
        try:
            return data["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"oMLX 返回格式异常: {data}") from e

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


def extract_json_block(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        lines = [ln for ln in lines if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()
    # try whole
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # find first [ or {
    for start_char, end_char in (("[", "]"), ("{", "}")):
        i = text.find(start_char)
        j = text.rfind(end_char)
        if i >= 0 and j > i:
            try:
                return json.loads(text[i : j + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("无法从模型输出解析 JSON")
