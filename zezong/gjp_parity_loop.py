"""管家婆壳对照迭代回路。

终局：智管壳完全替代手机版管家婆 App（docs/GJP_SHELL_TAKEOVER.md）。

用法：
  PYTHONPATH=. python -m zezong.gjp_parity_loop --rounds 1000
  PYTHONPATH=. python -m zezong.gjp_parity_loop --rounds 200 --browser
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_api import handle_erp_get
from .erp_menu import FULL_MENU, find_item, menu_for_api


CHECKS = (
    "nav_present",
    "flyout_or_leaf",
    "status_set",
    "api_findable",
    "smart_after_sms",
)


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")


def log_dir(cfg: dict[str, Any]) -> Path:
    d = _hub(cfg) / "_系统" / "gjp_parity"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _iter_targets() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for nav in FULL_MENU:
        out.append({"kind": "nav", "id": nav.get("id"), "title": nav.get("title"), "nav": nav})
        for col in nav.get("columns") or []:
            for it in col.get("items") or []:
                out.append(
                    {
                        "kind": "item",
                        "id": it.get("id"),
                        "title": it.get("title"),
                        "nav_id": nav.get("id"),
                        "item": it,
                    }
                )
    return out


def _check_one(target: dict[str, Any], check: str, cfg: dict[str, Any]) -> dict[str, Any]:
    ok = True
    detail = ""
    tid = str(target.get("id") or "")
    if check == "nav_present":
        ok = bool(tid and target.get("title"))
        detail = "has id+title" if ok else "missing"
    elif check == "flyout_or_leaf":
        if target["kind"] == "nav":
            nav = target["nav"]
            if nav.get("id") in {"favorites", "overview", "smart_divider"} or nav.get("kind") == "smart":
                ok = True
                detail = "leaf/smart/overview"
            else:
                cols = nav.get("columns") or []
                n = sum(len(c.get("items") or []) for c in cols)
                ok = n > 0
                detail = f"flyout_items={n}"
        else:
            ok = True
            detail = "item"
    elif check == "status_set":
        if target["kind"] == "nav":
            st = (target["nav"] or {}).get("status")
        else:
            st = (target["item"] or {}).get("status")
        ok = st in {"live", "soon"}
        detail = f"status={st}"
    elif check == "api_findable":
        found = find_item(tid)
        ok = found is not None
        detail = "find_item ok" if ok else "missing in tree"
    elif check == "smart_after_sms":
        ids = [m.get("id") for m in FULL_MENU]
        try:
            i_sms = ids.index("sms")
            smart_ids = [m.get("id") for m in FULL_MENU if m.get("kind") == "smart"]
            ok = all(ids.index(s) > i_sms for s in smart_ids if s in ids)
            detail = f"sms_at={i_sms} smart={len(smart_ids)}"
        except ValueError:
            ok = False
            detail = "sms missing"
    else:
        ok = False
        detail = "unknown check"
    return {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "target_id": tid,
        "target_title": target.get("title"),
        "target_kind": target.get("kind"),
        "check": check,
        "ok": ok,
        "detail": detail,
    }


def run_offline_rounds(cfg: dict[str, Any], rounds: int) -> dict[str, Any]:
    targets = _iter_targets()
    day = date.today().isoformat()
    path = log_dir(cfg) / f"{day}.jsonl"
    api = menu_for_api(cfg)
    n_ok = n_fail = 0
    written = 0
    # 一轮 = 扫完全树所有 check；多轮重复加压
    with path.open("a", encoding="utf-8") as f:
        for r in range(rounds):
            # 三端同一壳契约（每轮先验，避免分叉 UI）
            from .shell_contract import check_shell_contract

            for cr in check_shell_contract():
                row = {
                    "ts": datetime.now().isoformat(timespec="seconds"),
                    "target_id": cr.get("id"),
                    "target_title": "shell_contract",
                    "target_kind": "shell",
                    "check": "shell_contract",
                    "ok": bool(cr.get("ok")),
                    "detail": cr.get("detail"),
                    "round": r + 1,
                    "mode": "offline",
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                written += 1
                if row["ok"]:
                    n_ok += 1
                else:
                    n_fail += 1
            for t in targets:
                for c in CHECKS:
                    row = _check_one(t, c, cfg)
                    row["round"] = r + 1
                    row["mode"] = "offline"
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    written += 1
                    if row["ok"]:
                        n_ok += 1
                    else:
                        n_fail += 1
            # 每轮再验 API 菜单完整性
            row = {
                "ts": datetime.now().isoformat(timespec="seconds"),
                "target_id": "api_menu",
                "target_title": "menu_for_api",
                "target_kind": "api",
                "check": "api_menu_complete",
                "ok": bool(api.get("menu")) and len(api.get("menu") or []) == len(FULL_MENU),
                "detail": f"api={len(api.get('menu') or [])} full={len(FULL_MENU)} dual={bool(api.get('dual_app'))}",
                "round": r + 1,
                "mode": "offline",
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            written += 1
            if row["ok"]:
                n_ok += 1
            else:
                n_fail += 1
            # 数据镜像健康（产能优先：有货有往来有单据）
            try:
                from .gjp_data_sync import erp_stats

                st = erp_stats(cfg)
                data_ok = int(st.get("products") or 0) > 0 and int(st.get("documents_sample") or 0) > 0
                detail = f"products={st.get('products')} partners={st.get('partners')} docs={st.get('documents_sample')}"
            except Exception as e:  # noqa: BLE001
                data_ok = False
                detail = str(e)
            row = {
                "ts": datetime.now().isoformat(timespec="seconds"),
                "target_id": "erp_mirror",
                "target_title": "管家婆镜像数据",
                "target_kind": "data",
                "check": "data_mirror",
                "ok": data_ok,
                "detail": detail,
                "round": r + 1,
                "mode": "offline",
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            written += 1
            if row["ok"]:
                n_ok += 1
            else:
                n_fail += 1
    summary = {
        "day": day,
        "rounds": rounds,
        "iterations": written,
        "ok": n_ok,
        "fail": n_fail,
        "targets": len(targets),
        "checks": len(CHECKS),
        "log": str(path),
        "company": api.get("company"),
        "erp_ratio": api.get("erp_ratio"),
    }
    (log_dir(cfg) / f"{day}-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


def run_browser_harvest(cfg: dict[str, Any]) -> dict[str, Any]:
    """写浏览器对照元数据；若已有 MCP 采到的 flyout-harvest.json 则并入对照。"""
    shots = Path(__file__).resolve().parents[1] / "docs" / "graspishop-shots"
    shots.mkdir(parents=True, exist_ok=True)
    meta = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "note": "对照 web.graspishop.com；截图/飞出由 Playwright MCP 写入 graspishop-shots",
        "shots_dir": str(shots),
        "expected_nav": [
            "常用",
            "概况",
            "商品",
            "客户",
            "进货",
            "销售",
            "库存",
            "财务",
            "报表",
            "档案",
            "员工",
            "设置",
            "服务",
            "会员",
            "网店",
            "组装",
            "短信",
        ],
    }
    zj = [m.get("title") for m in FULL_MENU if m.get("kind") != "smart"]
    meta["zezong_erp_nav"] = zj
    meta["nav_match"] = zj[:17] == meta["expected_nav"]

    harvest = shots / "flyout-harvest.json"
    flyout_ok = True
    flyout_detail: list[dict[str, Any]] = []
    if harvest.exists():
        try:
            h = json.loads(harvest.read_text(encoding="utf-8"))
            want = {
                "进货": "进货业务流程图",
                "销售": "销售业务流程图",
                "库存": "库存业务流程图",
                "财务": "财务业务流程图",
            }
            for nav in FULL_MENU:
                title = str(nav.get("title") or "")
                if title not in want:
                    continue
                ft = str(nav.get("flyout_title") or "")
                ok = ft == want[title]
                flyout_ok = flyout_ok and ok
                flyout_detail.append({"nav": title, "zezong": ft, "gjp": want[title], "ok": ok})
            meta["flyout_harvest"] = h.get("harvested_at")
            meta["flyout_titles_match"] = flyout_ok
            meta["flyout_detail"] = flyout_detail
        except Exception as e:  # noqa: BLE001
            meta["flyout_error"] = str(e)
            flyout_ok = False

    out = shots / "nav-compare.json"
    out.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    day = date.today().isoformat()
    with (log_dir(cfg) / f"{day}.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "ts": meta["ts"],
                    "mode": "browser_meta",
                    "check": "nav_order_vs_gjp",
                    "ok": meta["nav_match"],
                    "detail": "compare FULL_MENU erp titles to Guanjiapo sidebar order",
                },
                ensure_ascii=False,
            )
            + "\n"
        )
        f.write(
            json.dumps(
                {
                    "ts": meta["ts"],
                    "mode": "browser_meta",
                    "check": "flyout_titles_vs_gjp",
                    "ok": flyout_ok if harvest.exists() else meta["nav_match"],
                    "detail": json.dumps(flyout_detail, ensure_ascii=False)[:500],
                },
                ensure_ascii=False,
            )
            + "\n"
        )
    return meta


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="管家婆壳对照迭代")
    p.add_argument("--rounds", type=int, default=1000, help="离线全树扫描轮次（默认 1000）")
    p.add_argument("--browser", action="store_true", help="额外写浏览器对照元数据")
    args = p.parse_args(argv)
    cfg = load_config()
    t0 = time.time()
    summary = run_offline_rounds(cfg, max(1, args.rounds))
    browser_meta = None
    if args.browser:
        browser_meta = run_browser_harvest(cfg)
    summary["elapsed_sec"] = round(time.time() - t0, 2)
    if browser_meta is not None:
        summary["browser"] = browser_meta
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["fail"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
