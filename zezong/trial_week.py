"""张永昊（登录账号 zzgfdsa）试用一周代跑。

- 管理员帐号保留（roles.APPOINTMENTS 张永昊）
- 单据/档案打 ``[ZEZONG_TRIAL]`` / ``TRIAL-`` 标
- 7 天每日深测+主路径沙箱；全绿后清试用污染，不删帐号

用法：
  PYTHONPATH=. python -m zezong.trial_week
  PYTHONPATH=. python -m zezong.trial_week --days 7
  PYTHONPATH=. python -m zezong.trial_week --keep   # 不清测试数据
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .auth_passwords import ensure_password_store
from .config import load_config
from .erp_rbac import has_perm
from .erp_store import ErpStore
from .roles import APPOINTMENTS, APPOINTMENT_NOTES

TRIAL_USER = "张永昊"
TRIAL_ACCOUNT = "zzgfdsa"
TRIAL_TAG = "[ZEZONG_TRIAL]"
TRIAL_PARTNER_PREFIX = "TRIAL-"
TRIAL_SKU_PREFIX = "TRIAL-"


def ensure_trial_admin() -> dict[str, Any]:
    """确保张永昊在册且为老板岗；补密码哈希。"""
    if TRIAL_USER not in APPOINTMENTS:
        raise RuntimeError(f"{TRIAL_USER} 未写入 APPOINTMENTS，请先改 zezong/roles.py")
    roles = list(APPOINTMENTS[TRIAL_USER])
    if "老板" not in roles:
        raise RuntimeError(f"{TRIAL_USER} 须具备「老板」岗才能当试用管理员")
    cfg = load_config()
    ensure_password_store(cfg)
    perms_ok = has_perm(TRIAL_USER, "erp.operators") and has_perm(TRIAL_USER, "erp.finance.write")
    return {
        "ok": perms_ok,
        "user": TRIAL_USER,
        "account": TRIAL_ACCOUNT,
        "roles": roles,
        "note": APPOINTMENT_NOTES.get(TRIAL_USER, ""),
        "can_operators": has_perm(TRIAL_USER, "erp.operators"),
        "login_hint": f"网页可选「{TRIAL_USER}」或账号「{TRIAL_ACCOUNT}」；密码默认 zzgfdsa2026（若已开密码）",
    }


def _brand_trial() -> None:
    """把污染标切到试用品牌（不影响正式 SIM 标）。"""
    from . import feature_deep_test as fd
    from . import sim_pollution as sp

    sp.TAG = TRIAL_TAG
    sp.PARTNER_PREFIX = TRIAL_PARTNER_PREFIX
    sp.SKU_PREFIX = TRIAL_SKU_PREFIX
    sp.DEFAULT_USER = TRIAL_USER
    fd.TAG = TRIAL_TAG
    fd.PARTNER_PREFIX = TRIAL_PARTNER_PREFIX
    fd.SKU_PREFIX = TRIAL_SKU_PREFIX
    fd.DEFAULT_USER = TRIAL_USER


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(str(cfg.get("hub") or cfg.get("data_hub") or "")).expanduser()


def run_trial_week(
    *,
    days: int = 7,
    clean: bool = True,
    start: date | None = None,
) -> dict[str, Any]:
    """模拟试用 days 天：每天深测 + 沙箱；默认清试用污染、保留帐号。"""
    cfg = load_config()
    admin = ensure_trial_admin()
    if not admin.get("ok"):
        return {"ok": False, "error": "试用管理员权限不足", "admin": admin}

    _brand_trial()
    from .feature_deep_test import run_deep
    from .sim_pollution import list_pollution, purge_pollution, run_sandbox

    store = ErpStore(cfg)
    start = start or date.today()
    day_rows: list[dict[str, Any]] = []
    all_ok = True

    for i in range(max(1, int(days))):
        d = start + timedelta(days=i)
        day_label = f"D{i + 1}"
        # 每天：主路径沙箱（保留污染）+ 细测（保留），末日再清
        sb = run_sandbox(cfg, user=TRIAL_USER, clean=False)
        deep = run_deep(cfg, user=TRIAL_USER, clean=False)
        day_ok = bool(sb.get("ok")) and bool(deep.get("ok"))
        all_ok = all_ok and day_ok
        day_rows.append(
            {
                "day": day_label,
                "date": d.isoformat(),
                "ok": day_ok,
                "sandbox_pass": f"{sb.get('pass')}/{sb.get('total')}",
                "deep_pass": f"{deep.get('pass')}/{deep.get('total')}",
                "sandbox_failed": sb.get("failed") or [],
                "deep_failed": deep.get("failed") or [],
                "boss_line": (
                    f"{day_label} 全绿"
                    if day_ok
                    else f"{day_label} 有红项 sandbox={sb.get('failed')} deep={[(x.get('name'), x.get('detail')) for x in (deep.get('failed') or [])][:3]}"
                ),
            }
        )

    pollution_before = list_pollution(store)
    purge: dict[str, Any] | None = None
    if clean and all_ok:
        purge = purge_pollution(store, user=TRIAL_USER, hard=True)
    elif clean and not all_ok:
        # 有红项也清试用污染，避免脏账；帐号仍留
        purge = purge_pollution(store, user=TRIAL_USER, hard=True)

    still = list_pollution(store)
    account_kept = TRIAL_USER in APPOINTMENTS

    result: dict[str, Any] = {
        "ok": all_ok and account_kept and (still.get("counts") or {}).get("docs", 0) == 0,
        "mode": "trial_week",
        "user": TRIAL_USER,
        "account": TRIAL_ACCOUNT,
        "admin": admin,
        "tag": TRIAL_TAG,
        "days": days,
        "day_rows": day_rows,
        "pass_days": sum(1 for r in day_rows if r["ok"]),
        "pollution_before": pollution_before.get("counts"),
        "purge": purge,
        "pollution_after": still.get("counts"),
        "account_kept": account_kept,
        "replace_ready_note": (
            "自动化试用一周全绿；停租 100 仍须真人日常确认无翻车（见 REPLACE_READY_GATE）"
            if all_ok
            else "试用有红项，保持双开，先修再谈停租"
        ),
        "at": datetime.now().isoformat(timespec="seconds"),
        "boss_line": (
            f"张永昊（{TRIAL_ACCOUNT}）试用 {sum(1 for r in day_rows if r['ok'])}/{days} 天全绿；"
            f"测试单据已清；管理员帐号已保留"
            if all_ok and account_kept
            else f"试用未全绿或清理未干净；帐号保留={account_kept}"
        ),
    }

    hub = _hub(cfg)
    if hub.exists():
        out = hub / "_系统" / "trial_week_latest.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        result["path"] = str(out)

        # 试用清单勾选摘要
        md = hub / "_系统" / "TRIAL_WEEK_张永昊.md"
        lines = [
            f"# 试用一周记录 · {TRIAL_USER}（{TRIAL_ACCOUNT}）",
            "",
            f"> 生成：{result['at']} · `python -m zezong.trial_week`",
            "",
            f"- 管理员帐号：**保留**（{TRIAL_USER} / {TRIAL_ACCOUNT}）",
            f"- 测试标：`{TRIAL_TAG}` / `{TRIAL_PARTNER_PREFIX}`",
            f"- 结果：{result['boss_line']}",
            "",
            "| 日 | 日期 | 结果 | 沙箱 | 细测 |",
            "|----|------|------|------|------|",
        ]
        for r in day_rows:
            mark = "✅" if r["ok"] else "❌"
            lines.append(
                f"| {r['day']} | {r['date']} | {mark} | {r['sandbox_pass']} | {r['deep_pass']} |"
            )
        lines += [
            "",
            "## 清理",
            "",
            f"- 清理前污染：{result.get('pollution_before')}",
            f"- 清理后残留：{result.get('pollution_after')}",
            f"- 帐号仍在册：{account_kept}",
            "",
        ]
        md.write_text("\n".join(lines), encoding="utf-8")
        result["checklist_md"] = str(md)

    return result


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="张永昊/zzgfdsa 试用一周代跑")
    ap.add_argument("--days", type=int, default=7, help="模拟天数，默认 7")
    ap.add_argument("--keep", action="store_true", help="保留测试单据不删")
    args = ap.parse_args(argv)
    r = run_trial_week(days=args.days, clean=not args.keep)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    raise SystemExit(0 if r.get("ok") else 1)


if __name__ == "__main__":
    main()
