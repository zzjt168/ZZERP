from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd


def _norm_header(h: Any) -> str:
    s = str(h or "").strip().replace("\n", "").replace(" ", "")
    return s


def _match_col(columns: list[str], aliases: list[str]) -> str | None:
    cols_norm = {_norm_header(c): c for c in columns}
    for a in aliases:
        an = _norm_header(a)
        if an in cols_norm:
            return cols_norm[an]
    # fuzzy contains
    for a in aliases:
        an = _norm_header(a)
        for cn, orig in cols_norm.items():
            if an and (an in cn or cn in an):
                return orig
    return None


def _to_float(v: Any) -> float:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "").replace("￥", "").replace("¥", "")
    s = re.sub(r"[^\d.\-]", "", s)
    if not s or s in {".", "-", "-."}:
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def load_salary_file(path: str | Path, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(str(path))
    if path.suffix.lower() in {".xlsx", ".xlsm", ".xls"}:
        df = pd.read_excel(path, dtype=object)
    else:
        # try utf-8 then gbk
        try:
            df = pd.read_csv(path, dtype=object)
        except UnicodeDecodeError:
            df = pd.read_csv(path, dtype=object, encoding="gbk")

    aliases = ((cfg.get("salary") or {}).get("column_aliases")) or {}
    cols = [str(c) for c in df.columns]
    name_col = _match_col(cols, aliases.get("person_name") or ["姓名"])
    if not name_col:
        raise ValueError(f"找不到姓名列。当前表头：{cols}")

    mapping = {
        "base_salary": _match_col(cols, aliases.get("base_salary") or []),
        "position_salary": _match_col(cols, aliases.get("position_salary") or []),
        "allowance": _match_col(cols, aliases.get("allowance") or []),
        "social_company": _match_col(cols, aliases.get("social_company") or []),
        "social_personal": _match_col(cols, aliases.get("social_personal") or []),
        "tax": _match_col(cols, aliases.get("tax") or []),
        "other": _match_col(cols, aliases.get("other") or []),
        "net_pay": _match_col(cols, aliases.get("net_pay") or []),
        "gross_pay": _match_col(cols, aliases.get("gross_pay") or []),
        "dept": _match_col(cols, aliases.get("dept") or []),
        "title": _match_col(cols, aliases.get("title") or []),
    }

    rows: list[dict[str, Any]] = []
    for _, r in df.iterrows():
        name = str(r.get(name_col) or "").strip()
        if not name or name in {"姓名", "合计", "小计", "nan", "None"}:
            continue
        item = {"person_name": name}
        for k, col in mapping.items():
            if not col:
                item[k] = 0.0 if k not in {"dept", "title"} else ""
                continue
            if k in {"dept", "title"}:
                item[k] = str(r.get(col) or "").strip()
            else:
                item[k] = _to_float(r.get(col))
        # derive gross if missing
        if not item.get("gross_pay"):
            item["gross_pay"] = (
                float(item.get("base_salary") or 0)
                + float(item.get("position_salary") or 0)
                + float(item.get("allowance") or 0)
            )
        rows.append(item)
    return rows
