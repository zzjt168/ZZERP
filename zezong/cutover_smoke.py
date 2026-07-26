"""停租可执行冒烟：销售下订 → 仓库出库 → 财务收款（多角色）。"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_rbac import can_write_doc, has_perm
from .erp_store import ErpStore


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(str(cfg.get("hub") or cfg.get("data_hub") or "")).expanduser()


def run(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    store = ErpStore(cfg)
    checks: list[dict[str, Any]] = []
    ok = True

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok
        if not cond:
            ok = False
        checks.append({"name": name, "ok": bool(cond), "detail": detail})

    # 分权铁律
    check("张正博可管操作员", has_perm("张正博", "erp.operators"))
    check("陈犇不管操作员", not has_perm("陈犇", "erp.operators"))
    check("销售可开销订", can_write_doc("王霜琴", "so"))
    check("销售不能出库", not can_write_doc("王霜琴", "outbound"))
    check("仓库可出库", can_write_doc("林凤娟", "outbound"))
    check("财务可收款", can_write_doc("裴衣非", "receipt"))

    # 污染数据统一走 sim_pollution 标记，冒烟结束硬删（不留停租脏数据）
    from .sim_pollution import TAG, run_sim, purge_pollution

    sim = run_sim(cfg, user="张正博", clean=False)
    check("模拟全链路(入库出库收款退货退款)", bool(sim.get("ok")), sim.get("boss_line", ""))
    for s in sim.get("steps") or []:
        check("· " + str(s.get("name")), bool(s.get("ok")), str(s.get("detail") or ""))

    # 往来 / 仓库可写（额外能力，非污染主路径）
    try:
        store.upsert_partner(f"SIM-冒烟往来B", kind="customer", contact="测", phone="1", note=TAG)
        check("往来建档", True)
    except Exception as e:  # noqa: BLE001
        check("往来建档", False, str(e))
    try:
        store.add_warehouse("SIM-冒烟仓")
        check("仓库建档", True)
    except Exception as e:  # noqa: BLE001
        check("仓库建档", False, str(e))

    purge = purge_pollution(store, user="张正博", hard=True)
    check("污染一键清除", bool(purge.get("ok")), purge.get("boss_line", ""))

    result = {
        "ok": ok,
        "at": datetime.now().isoformat(timespec="seconds"),
        "checks": checks,
        "pass": sum(1 for c in checks if c["ok"]),
        "total": len(checks),
        "sim": {"docs": sim.get("docs"), "tag": TAG},
        "purge": purge.get("deleted"),
        "boss_line": (
            "停租冒烟全绿且污染已清：可按 CUTOVER_EXECUTABLE 开试用一周"
            if ok
            else "停租冒烟有红项：先修再试用，管家婆双开别停"
        ),
        "doc": "docs/CUTOVER_EXECUTABLE.md",
    }
    hub = _hub(cfg)
    if hub and hub.exists():
        out_path = hub / "_系统" / "cutover_smoke_latest.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        result["path"] = str(out_path)
    return result


def main() -> None:
    r = run()
    print(json.dumps(r, ensure_ascii=False, indent=2))
    raise SystemExit(0 if r.get("ok") else 1)


if __name__ == "__main__":
    main()
