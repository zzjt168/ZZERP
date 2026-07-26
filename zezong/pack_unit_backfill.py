"""从品名回填 product_units，并把疑似「箱/盘/袋价」成本折到「个」。

用法：
  PYTHONPATH=. python -m zezong.pack_unit_backfill --dry-run
  PYTHONPATH=. python -m zezong.pack_unit_backfill --apply
  PYTHONPATH=. python -m zezong.pack_unit_backfill --apply --fix-cost
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any

from .erp_store import erp_db_path
from .pack_unit_parse import (
    PackUnitPlan,
    canonical_unit_name,
    parse_pack_units_from_name,
    suggest_piece_cost,
)


def _skip_sku(sku: str, name: str) -> bool:
    s = (sku or "").strip()
    n = (name or "").strip()
    if not s or s.startswith("CHK-") or s.startswith("SIM-") or s.startswith("TRIAL-"):
        return True
    if n.startswith("销售单 ") or n.startswith("进货单 "):
        return True
    return False


def _existing_ok(con: sqlite3.Connection, pid: int, plan: PackUnitPlan) -> bool:
    """已有单位表且与解析结果一致（rate 误差 <1%，包=袋别名）则跳过覆盖。"""
    rows = con.execute(
        "SELECT unit_name, rate, is_base FROM product_units WHERE product_id=?",
        (pid,),
    ).fetchall()
    if not rows:
        return False
    by_name: dict[str, float] = {}
    for r in rows:
        key = canonical_unit_name(str(r["unit_name"] or ""))
        by_name[key] = float(r["rate"] or 0)
    if not any(v > 1.0001 for v in by_name.values()):
        return False
    # 正式名必须齐（含把历史「袋」归一成「包」）
    raw_names = {str(r["unit_name"] or "") for r in rows}
    for uname, rate, _is_base in plan.units:
        if rate <= 1.0001:
            continue
        got = by_name.get(uname)
        if got is None:
            return False
        if abs(got - rate) / rate > 0.01:
            return False
        if uname == "包" and "包" not in raw_names:
            # 库里还是「袋」→ 需要重写正式名
            return False
    return True


def backfill(
    db_path: Path,
    *,
    apply: bool = False,
    fix_cost: bool = False,
    force: bool = False,
    limit: int = 0,
) -> dict[str, Any]:
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    products = con.execute(
        "SELECT id, sku, name, unit, cost, price, use_multi_unit FROM products ORDER BY id"
    ).fetchall()

    stats: dict[str, Any] = {
        "scanned": 0,
        "parsed": 0,
        "would_write_units": 0,
        "wrote_units": 0,
        "skipped_ok": 0,
        "skipped_noise": 0,
        "unparsed": 0,
        "would_fix_cost": 0,
        "fixed_cost": 0,
        "by_kind": {"terminal": 0, "housing": 0},
        "samples": [],
    }

    for row in products:
        if limit and stats["scanned"] >= limit:
            break
        stats["scanned"] += 1
        pid = int(row["id"])
        sku = str(row["sku"] or "")
        name = str(row["name"] or "")
        if _skip_sku(sku, name):
            stats["skipped_noise"] += 1
            continue
        plan = parse_pack_units_from_name(name)
        if not plan:
            stats["unparsed"] += 1
            continue
        stats["parsed"] += 1
        stats["by_kind"][plan.kind] = stats["by_kind"].get(plan.kind, 0) + 1

        if (not force) and _existing_ok(con, pid, plan):
            stats["skipped_ok"] += 1
            sample_action = "skip_ok"
        else:
            stats["would_write_units"] += 1
            sample_action = "write_units"
            if apply:
                con.execute("DELETE FROM product_units WHERE product_id=?", (pid,))
                for uname, rate, is_base in plan.units:
                    con.execute(
                        """INSERT INTO product_units(product_id,unit_name,rate,is_base)
                           VALUES(?,?,?,?)""",
                        (pid, uname, float(rate), 1 if is_base else 0),
                    )
                con.execute(
                    "UPDATE products SET use_multi_unit=1, unit=? WHERE id=?",
                    ("PCS", pid),
                )
                stats["wrote_units"] += 1

        cost_info = None
        if fix_cost:
            old = float(row["cost"] or 0)
            price = float(row["price"] or 0)
            new_cost, reason = suggest_piece_cost(old, price, plan)
            if reason.startswith("fold_by_") and abs(new_cost - old) > 1e-9:
                stats["would_fix_cost"] += 1
                cost_info = {"old": old, "new": new_cost, "reason": reason}
                if apply:
                    con.execute("UPDATE products SET cost=? WHERE id=?", (new_cost, pid))
                    # 库存均价若同尺度也折
                    inv = con.execute(
                        "SELECT warehouse, avg_cost FROM inventory WHERE product_id=?",
                        (pid,),
                    ).fetchall()
                    for ir in inv:
                        ac = float(ir["avg_cost"] or 0)
                        nac, nreason = suggest_piece_cost(ac, price, plan)
                        if nreason.startswith("fold_by_") and abs(nac - ac) > 1e-9:
                            con.execute(
                                "UPDATE inventory SET avg_cost=? WHERE product_id=? AND warehouse=?",
                                (nac, pid, ir["warehouse"]),
                            )
                    stats["fixed_cost"] += 1

        if len(stats["samples"]) < 12 and sample_action == "write_units":
            stats["samples"].append(
                {
                    "sku": sku,
                    "name": name[:80],
                    "plan": plan.as_dict(),
                    "cost_fix": cost_info,
                }
            )

    if apply:
        con.commit()
    con.close()
    stats["apply"] = apply
    stats["fix_cost"] = fix_cost
    stats["db"] = str(db_path)
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="品名→多单位回填（端子/胶壳）")
    ap.add_argument("--dry-run", action="store_true", help="只统计不写库（默认）")
    ap.add_argument("--apply", action="store_true", help="写库")
    ap.add_argument("--fix-cost", action="store_true", help="把疑似箱/盘/包成本折到个")
    ap.add_argument("--force", action="store_true", help="即使 rate 已对也重写（如 袋→包）")
    ap.add_argument("--limit", type=int, default=0, help="最多扫描 N 个商品（测用）")
    ap.add_argument("--db", type=str, default="", help="覆盖库路径")
    args = ap.parse_args(argv)

    apply = bool(args.apply) and not bool(args.dry_run)
    db = Path(args.db) if args.db else erp_db_path({})
    stats = backfill(
        db,
        apply=apply,
        fix_cost=bool(args.fix_cost),
        force=bool(args.force),
        limit=int(args.limit or 0),
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
