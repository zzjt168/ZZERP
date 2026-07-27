#!/usr/bin/env bash
# 向停租前进 · 每日固定动作（smoke + 体检 + 双轨快照）
# 用法：
#   bash scripts/cutover_forward.sh           # 日常
#   bash scripts/cutover_forward.sh --absorb  # 额外跑吸收（需管家婆会话有效）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
HUB="${HUB:-/Users/admin/ai-hq/泽众人效管理系统}"
STAMP="$(date +%Y%m%d_%H%M%S)"
LOG_DIR="$ROOT/tmp/logs"
mkdir -p "$LOG_DIR" "$HUB/_系统/backups" "$HUB/_系统/cutover_forward"

if [[ -f "$ROOT/.venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$ROOT/.venv/bin/activate"
fi
export PYTHONPATH=.

echo "== cutover_forward $STAMP =="

# 1) 停租冒烟 43 项
PYTHONPATH=. python -m zezong.cutover_smoke | tee "$LOG_DIR/cutover_smoke_latest.json" >/dev/null
SMOKE_OK="$(python3 -c "import json; print(json.load(open('$LOG_DIR/cutover_smoke_latest.json'))['ok'])")"
echo "smoke ok=$SMOKE_OK"

# 2) 能力体检 → replace_ready
PYTHONPATH=. python -m zezong.capability_audit | tee "$LOG_DIR/capability_audit_latest.json" >/dev/null
RR="$(python3 -c "import json; print(json.load(open('$LOG_DIR/capability_audit_latest.json'))['scores']['replace_ready'])")"
echo "replace_ready=$RR"

# 3) 双轨快照（昨日本地；填 --gjp-* 可对比管家婆）
YDAY="$(python3 -c "from datetime import date,timedelta; print((date.today()-timedelta(days=1)).isoformat())")"
PYTHONPATH=. python -m zezong.dual_track_recon --date "$YDAY" | tee "$LOG_DIR/dual_track_recon_latest.json" >/dev/null

# 4) 汇总写入资料库
python3 - <<PY
import json
from datetime import datetime
from pathlib import Path
hub = Path("$HUB") / "_系统" / "cutover_forward"
hub.mkdir(parents=True, exist_ok=True)
snap = {
    "at": datetime.now().isoformat(timespec="seconds"),
    "stamp": "$STAMP",
    "smoke": json.loads(Path("$LOG_DIR/cutover_smoke_latest.json").read_text()),
    "audit": json.loads(Path("$LOG_DIR/capability_audit_latest.json").read_text()),
    "dual_track": json.loads(Path("$LOG_DIR/dual_track_recon_latest.json").read_text()),
}
out = hub / f"{datetime.now():%Y-%m-%d}.json"
out.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
(hub / "latest.json").write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
boss = (
    f"停租进度 {snap['audit']['scores']['replace_ready']}% · "
    f"冒烟 {snap['smoke']['pass']}/{snap['smoke']['total']} · "
    f"菜单 live {snap['audit']['scores'].get('menu_live_pct')}%"
)
(hub / "latest_boss.txt").write_text(boss + "\\n", encoding="utf-8")
print(boss)
PY

# 5) 可选吸收
if [[ "${1:-}" == "--absorb" ]]; then
  echo "absorb: starting cutover_3day_absorb.sh ..."
  bash "$ROOT/scripts/cutover_3day_absorb.sh" || echo "absorb failed (check GJP session / JWTModelToken)"
fi

echo "DONE → $HUB/_系统/cutover_forward/latest_boss.txt"
