"""导出 FastAPI OpenAPI JSON（必做包 I · 对外发布包）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_openapi_dict() -> dict[str, Any]:
    from zzgate.api.app import create_app

    return create_app().openapi()


def export_openapi_json(
    out: str | Path,
    *,
    indent: int = 2,
) -> Path:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = build_openapi_dict()
    text = json.dumps(payload, ensure_ascii=False, indent=indent)
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text, encoding="utf-8")
    return path


__all__ = ["build_openapi_dict", "export_openapi_json"]
