from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config.json"


def load_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or DEFAULT_CONFIG
    with cfg_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    # resolve relative db path
    db = Path(data.get("database_path", "data/zezong.db"))
    if not db.is_absolute():
        db = ROOT / db
    data["database_path"] = str(db)
    data["_config_path"] = str(cfg_path)
    data["_root"] = str(ROOT)
    return data


def save_config(data: dict[str, Any], path: Path | None = None) -> None:
    cfg_path = path or Path(data.get("_config_path", DEFAULT_CONFIG))
    out = {k: v for k, v in data.items() if not k.startswith("_")}
    # store db relative if under root
    root = Path(data.get("_root", ROOT))
    db = Path(out["database_path"])
    try:
        out["database_path"] = str(db.relative_to(root))
    except ValueError:
        out["database_path"] = str(db)
    with cfg_path.open("w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
