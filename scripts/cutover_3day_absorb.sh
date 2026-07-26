#!/usr/bin/env bash
# 停租前 3 天：每日全量吸收管家婆 → 泽众主库
# 用法：bash scripts/cutover_3day_absorb.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH=.
export PYTHONUNBUFFERED=1
HUB="${HUB:-/Users/admin/ai-hq/泽众人效管理系统}"
STAMP="$(date +%Y%m%d_%H%M%S)"
LOG_DIR="$ROOT/tmp/logs"
mkdir -p "$LOG_DIR" "$HUB/_系统/backups"

# 备份主库
cp -a "$HUB/_系统/zezong_erp.db" "$HUB/_系统/backups/zezong_erp.daily_${STAMP}.db"

LOG_FILE="$LOG_DIR/cutover_absorb_${STAMP}.log"
# 避免 `python <<PY | tee` 在部分 bash 下把 heredoc 误解析；改成分步写日志
python3 -u - <<'PY' >"$LOG_FILE" 2>&1
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from zezong.config import load_config
from zezong.gjp_one_click import one_click_absorb, DEFAULT_LIVE_KINDS, DEFAULT_PENDING_KINDS

cfg = load_config()
extra = ["stock_transfer", "stock_adjust", "stock_check"]
live_kinds = list(dict.fromkeys(DEFAULT_LIVE_KINDS + extra))
pending_kinds = list(dict.fromkeys(DEFAULT_PENDING_KINDS + extra + ["so", "po", "inbound", "outbound"]))
print("START", datetime.now().isoformat(timespec="seconds"), flush=True)
result = one_click_absorb(
    cfg,
    do_export=False,  # 停租冲刺：跳过慢 Excel，主走网页 live+pending
    do_pull=True,
    do_live=True,
    do_pending=True,
    # 全量 refresh_all_order_exec_states 易占满 CPU 卡住；冲刺阶段跳过，事后单独轻量刷新
    do_refresh_states=False,
    full_cover=True,
    live_kinds=live_kinds,
    pending_kinds=pending_kinds,
    pagesize=100,
    detail_limit=80,
    pending_limit=1200,
    workers=6,
)
print("SUMMARY:", result.get("summary"), flush=True)
print("session_ok=", result.get("session_ok"), "ok=", result.get("ok"), flush=True)
Path("tmp/logs/cutover_absorb_latest.json").write_text(
    json.dumps(
        {
            "at": result.get("at"),
            "ok": result.get("ok"),
            "session_ok": result.get("session_ok"),
            "summary": result.get("summary"),
            "coverage": result.get("coverage"),
            "live_ok": (result.get("live") or {}).get("ok"),
            "pending_ok": (result.get("pending") or {}).get("ok"),
            "export_erp": ((result.get("export") or {}).get("erp_import") if isinstance(result.get("export"), dict) else None),
        },
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)
if not result.get("session_ok"):
    raise SystemExit(2)
if not result.get("ok"):
    raise SystemExit(3)
PY
tail -n 30 "$LOG_FILE"
echo "DONE $STAMP"
