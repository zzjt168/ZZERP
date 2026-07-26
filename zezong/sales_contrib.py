"""销售贡献：笔名对照 + 按月录入（毛利/毛利率）。"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .db import Database

# 销售系统笔名 → 公司员工真名（SSOT，可被 config 覆盖）
DEFAULT_PEN_NAMES: dict[str, str] = {
    "马经理": "马洁",
    "李飞扬": "李力",
    "王经理": "饶小川",
    "贺青山": "贺茂华",
    "裴珩": "裴衣非",
    "王好": "王霜琴",
    "陈经理": "陈犇",
    "李蓉": "李荣",
    "刘主任": "刘毅",
}

# 管理员/测试号：不登记
DEFAULT_SKIP_PEN_NAMES: set[str] = {
    "张总开发/陈犇跟进",
    "张总开发",
}


def pen_name_map(cfg: dict[str, Any] | None = None) -> dict[str, str]:
    cfg = cfg or load_config()
    sales = cfg.get("sales") or {}
    m = dict(DEFAULT_PEN_NAMES)
    m.update({str(k): str(v) for k, v in (sales.get("pen_names") or {}).items()})
    return m


def skip_pen_names(cfg: dict[str, Any] | None = None) -> set[str]:
    cfg = cfg or load_config()
    sales = cfg.get("sales") or {}
    extra = {str(x) for x in (sales.get("skip_pen_names") or [])}
    return set(DEFAULT_SKIP_PEN_NAMES) | extra


def resolve_sales_name(pen_or_real: str, cfg: dict[str, Any] | None = None) -> str | None:
    """笔名→真名；跳过管理员；真名原样返回。"""
    n = str(pen_or_real or "").strip()
    if not n:
        return None
    if n in skip_pen_names(cfg):
        return None
    return pen_name_map(cfg).get(n, n)


# 2026-06 销售分析截图录入（全部仓库·批发/零售）
JUNE_2026_RAW: list[dict[str, Any]] = [
    {"pen_name": "李飞扬", "gross_profit": 144239.234, "margin_pct": 29.0},
    {"pen_name": "王经理", "gross_profit": 133299.8636, "margin_pct": 24.19},
    {"pen_name": "贺青山", "gross_profit": 113362.4204, "margin_pct": 24.06},
    {"pen_name": "裴珩", "gross_profit": 83564.7258, "margin_pct": 29.72},
    {"pen_name": "王好", "gross_profit": 77855.3048, "margin_pct": 23.48},
    {"pen_name": "林凤娟", "gross_profit": 68263.6982, "margin_pct": 26.32},
    {"pen_name": "陈经理", "gross_profit": 59108.4636, "margin_pct": 25.55},
    {"pen_name": "李蓉", "gross_profit": 50969.4465, "margin_pct": 20.03},
    {"pen_name": "裴向静", "gross_profit": 49819.2494, "margin_pct": 26.65},
    {"pen_name": "马经理", "gross_profit": 33452.9432, "margin_pct": 31.31},
    {"pen_name": "刘主任", "gross_profit": 24778.8243, "margin_pct": 26.58},
    {"pen_name": "裴志乾", "gross_profit": 17470.66, "margin_pct": 46.02},
    {"pen_name": "张总开发/陈犇跟进", "gross_profit": 359.9997, "margin_pct": 11.11},
]


def normalize_rows(
    raw_rows: list[dict[str, Any]],
    cfg: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i, r in enumerate(raw_rows, 1):
        pen = str(r.get("pen_name") or r.get("name") or "").strip()
        real = resolve_sales_name(pen, cfg)
        if real is None:
            continue
        gp = float(r.get("gross_profit") or 0)
        margin = float(r.get("margin_pct") or 0)
        # 毛利率若写成 0.29 则转为百分比
        if 0 < margin <= 1:
            margin *= 100
        out.append(
            {
                "rank": int(r.get("rank") or i),
                "pen_name": pen,
                "person_name": real,
                "gross_profit": round(gp, 4),
                "margin_pct": round(margin, 4),
            }
        )
    # 按毛利重排名次
    out.sort(key=lambda x: -x["gross_profit"])
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def sales_dir(cfg: dict[str, Any] | None = None) -> Path:
    cfg = cfg or load_config()
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    d = hub / "销售贡献"
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_period_json(
    period: str,
    raw_rows: list[dict[str, Any]],
    cfg: dict[str, Any] | None = None,
    *,
    source: str = "screenshot",
) -> Path:
    cfg = cfg or load_config()
    rows = normalize_rows(raw_rows, cfg)
    skipped = [
        str(r.get("pen_name") or "")
        for r in raw_rows
        if resolve_sales_name(str(r.get("pen_name") or ""), cfg) is None
    ]
    payload = {
        "app": "泽众智管",
        "kind": "sales_contribution",
        "period": period,
        "updatedAt": datetime.now().isoformat(timespec="seconds"),
        "source": source,
        "penNames": pen_name_map(cfg),
        "skipped": [s for s in skipped if s],
        "kpi": {
            "people": len(rows),
            "grossProfitTotal": round(sum(r["gross_profit"] for r in rows), 4),
            "avgMarginPct": round(
                (sum(r["gross_profit"] * r["margin_pct"] for r in rows) / sum(r["gross_profit"] for r in rows))
                if rows and sum(r["gross_profit"] for r in rows)
                else 0,
                2,
            ),
        },
        "people": rows,
    }
    out = sales_dir(cfg) / f"{period}.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    # 笔名对照单独存一份，方便以后改
    alias_path = sales_dir(cfg) / "笔名对照.json"
    alias_path.write_text(
        json.dumps(
            {
                "pen_names": pen_name_map(cfg),
                "skip_pen_names": sorted(skip_pen_names(cfg)),
                "updatedAt": payload["updatedAt"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return out


def load_period_json(path: Path, cfg: dict[str, Any] | None = None) -> tuple[str, list[dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    period = str(data.get("period") or path.stem)
    people = data.get("people") or []
    # 兼容已映射 / 未映射
    raw = []
    for p in people:
        raw.append(
            {
                "pen_name": p.get("pen_name") or p.get("person_name"),
                "gross_profit": p.get("gross_profit"),
                "margin_pct": p.get("margin_pct"),
                "rank": p.get("rank"),
            }
        )
    return period, normalize_rows(raw, cfg)


def ingest_period(
    period: str,
    raw_rows: list[dict[str, Any]],
    cfg: dict[str, Any] | None = None,
    *,
    source: str = "screenshot",
) -> dict[str, Any]:
    cfg = cfg or load_config()
    path = write_period_json(period, raw_rows, cfg, source=source)
    rows = normalize_rows(raw_rows, cfg)
    db = Database(cfg["database_path"])
    n = db.replace_sales_contrib(period, rows, source_file=path.name)
    return {
        "period": period,
        "people": n,
        "json": str(path),
        "gross_profit_total": round(sum(r["gross_profit"] for r in rows), 4),
        "names": [r["person_name"] for r in rows],
    }


def absorb_sales_hub(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """吸收 销售贡献/*.json。"""
    cfg = cfg or load_config()
    d = sales_dir(cfg)
    db = Database(cfg["database_path"])
    summary: dict[str, Any] = {"dir": str(d), "periods": {}}
    for path in sorted(d.glob("20*.json")):
        try:
            period, rows = load_period_json(path, cfg)
            n = db.replace_sales_contrib(period, rows, source_file=path.name)
            summary["periods"][period] = n
        except Exception as e:  # noqa: BLE001
            summary.setdefault("errors", []).append({"file": path.name, "error": str(e)})
    return summary


if __name__ == "__main__":
    r = ingest_period("2026-06", JUNE_2026_RAW, source="销售分析截图-2026-06")
    print(json.dumps(r, ensure_ascii=False, indent=2))
