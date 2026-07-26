"""管家婆 → 泽众智管：数据备份 / 取数优先通道。

老板口径：三端壳同一套路后，多余时间用来备份、取管家婆数据。

用法：
  PYTHONPATH=. python -m zezong.gjp_data_sync
  PYTHONPATH=. python -m zezong.gjp_data_sync --absorb
"""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .graspishop_bridge import (
    absorb_graspishop_exports,
    api_status,
    export_dir,
)


NEEDED_EXPORTS = (
    ("inventory", ("库存", "实时库存", "ERP实时库存"), "商品+库存数量"),
    ("ledger", ("经营历程",), "全量单据备份"),
    ("receivable", ("应收",), "客户欠款"),
    ("payable", ("应付",), "供应商欠款"),
    ("balance", ("账户余额", "资金"), "现金/银行"),
    ("sales", ("销售汇总", "销售明细"), "销售作战参考"),
    ("purchase", ("进货汇总", "进货明细"), "进货分析参考"),
)


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")


def backup_dir(cfg: dict[str, Any]) -> Path:
    d = _hub(cfg) / "_系统" / "gjp_backup"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _classify_name(name: str) -> str | None:
    n = name.lower()
    for kind, keys, _ in NEEDED_EXPORTS:
        for k in keys:
            if k.lower() in n or k in name:
                return kind
    return None


def scan_export_gaps(cfg: dict[str, Any]) -> dict[str, Any]:
    root = export_dir(cfg)
    present: dict[str, list[str]] = {k: [] for k, _, _ in NEEDED_EXPORTS}
    other: list[str] = []
    for p in root.iterdir():
        if p.name.startswith((".", "~", "_")) or p.name == "放这里.txt":
            continue
        if p.suffix.lower() not in {".xlsx", ".xls", ".csv", ".json"}:
            continue
        kind = _classify_name(p.name)
        if kind and kind in present:
            present[kind].append(p.name)
        else:
            other.append(p.name)
    missing = [
        {"kind": k, "purpose": purpose, "hint": f"请从管家婆导出含「{keys[0]}」的文件放到管家婆导出/"}
        for k, keys, purpose in NEEDED_EXPORTS
        if not present[k]
    ]
    return {
        "export_dir": str(root),
        "present": {k: v for k, v in present.items() if v},
        "missing": missing,
        "other_files": other,
        "coverage": f"{sum(1 for k,_,__ in NEEDED_EXPORTS if present[k])}/{len(NEEDED_EXPORTS)}",
    }


def erp_stats(cfg: dict[str, Any]) -> dict[str, Any]:
    from .erp_store import ErpStore, erp_db_path

    store = ErpStore(cfg)
    d = store.dashboard()
    return {
        "db": str(erp_db_path(cfg)),
        "products": len(store.list_products()),
        "partners": len(store.list_partners()),
        "documents_sample": len(store.list_documents(limit=50000)),
        "stock_skus": d.get("stock_skus"),
        "stock_qty": d.get("stock_qty"),
        "doc_counts": d.get("counts"),
    }


def write_backup_snapshot(cfg: dict[str, Any], *, absorb_result: dict[str, Any] | None = None) -> Path:
    """写一份可审计的备份清单（不含密钥）；并拷贝经营历程/库存到备份日目录。"""
    day = datetime.now().strftime("%Y-%m-%d")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = backup_dir(cfg) / day
    out_dir.mkdir(parents=True, exist_ok=True)

    gaps = scan_export_gaps(cfg)
    stats = erp_stats(cfg)
    report = {
        "at": datetime.now().isoformat(timespec="seconds"),
        "api_status": api_status(cfg),
        "erp": stats,
        "exports": gaps,
        "absorb": absorb_result,
        "notes": [
            "这是智管侧镜像备份报告；正本仍在管家婆。",
            "缺的导出种类见 exports.missing——补文件后再跑本命令。",
            "官方 API 开通后可改为自动拉，本报告仍作日备份。",
        ],
    }
    report_path = out_dir / f"mirror_report_{stamp}.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # 拷贝关键导出到日备份（大文件经营历程只硬链/拷一次）
    src_root = export_dir(cfg)
    for name in ("实时库存0.xlsx", "经营历程_全量.json", "管家婆快照.json"):
        src = src_root / name
        if not src.exists():
            continue
        dst = out_dir / name
        if dst.exists() and dst.stat().st_size == src.stat().st_size:
            continue
        try:
            shutil.copy2(src, dst)
        except OSError:
            pass

    # 轻量：拷贝 erp db 到日备份（若不太大）
    db = Path(stats["db"])
    if db.exists() and db.stat().st_size < 800_000_000:
        try:
            shutil.copy2(db, out_dir / f"zezong_erp_{stamp}.db")
        except OSError:
            pass

    latest = backup_dir(cfg) / "latest_mirror_report.json"
    latest.write_text(report_path.read_text(encoding="utf-8"), encoding="utf-8")
    return report_path


def run_sync(cfg: dict[str, Any] | None = None, *, do_absorb: bool = True) -> dict[str, Any]:
    cfg = cfg or load_config()
    absorb_result = None
    if do_absorb:
        absorb_result = absorb_graspishop_exports(cfg)
    path = write_backup_snapshot(cfg, absorb_result=absorb_result)
    gaps = scan_export_gaps(cfg)
    stats = erp_stats(cfg)
    return {
        "ok": True,
        "report": str(path),
        "erp": stats,
        "missing_exports": gaps.get("missing") or [],
        "coverage": gaps.get("coverage"),
        "api_status": api_status(cfg),
        "absorb": absorb_result,
    }


def main() -> None:
    p = argparse.ArgumentParser(description="管家婆数据吸收 + 镜像备份")
    p.add_argument("--absorb", action="store_true", help="先吸收导出目录再备份（默认也吸收）")
    p.add_argument("--no-absorb", action="store_true", help="只写备份报告，不吸收")
    args = p.parse_args()
    do_absorb = not args.no_absorb
    if args.absorb:
        do_absorb = True
    out = run_sync(do_absorb=do_absorb)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
