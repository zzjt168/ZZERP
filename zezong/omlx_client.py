"""兼容层：历史名 OmlxClient → 统一 LocalLlmClient（见 local_llm_client.py）。"""
from __future__ import annotations

from .local_llm_client import LocalLlmClient, extract_json_block

# 旧代码 `from .omlx_client import OmlxClient` 继续可用
OmlxClient = LocalLlmClient

__all__ = ["OmlxClient", "LocalLlmClient", "extract_json_block"]
