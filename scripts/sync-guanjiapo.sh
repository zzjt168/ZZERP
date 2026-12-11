#!/usr/bin/env bash
# 管家婆→泽众一键增量（AI/人可执行）。包装现有 17:30 同步，不平行造轮。
#
# 流程：核对本机凭据 → FORCE 增量（主账号换会话+拉增量+水位）→ 打印三校验数
#
# 用法：
#   bash scripts/sync-guanjiapo.sh              # 默认同步后推 VPS（与 run_gjp_auto_sync_1730 一致）
#   GJP_SYNC_PUSH_VPS=0 bash scripts/sync-guanjiapo.sh   # 只本机同步
#   bash scripts/sync-guanjiapo.sh --check-only  # 只打印三校验数，不拉数
#
# 凭据 SSOT：{data_hub}/_系统/gjp_main_account.local.json（chmod 600；见 docs/guanjiapo-api.md）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
export TZ="${TZ:-Asia/Shanghai}"
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Library/Developer/CommandLineTools}"

PY="${ROOT}/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  PY="$(command -v python3)"
fi

DOC="${ROOT}/docs/guanjiapo-api.md"
if [[ ! -f "$DOC" ]]; then
  echo "[WARN] 缺少 $DOC —— 同步前应先读 API 说明书记忆锚点" >&2
fi

resolve_hub() {
  if [[ -n "${ZZERP_DATA_HUB:-}" ]]; then
    printf '%s' "$ZZERP_DATA_HUB"
    return
  fi
  "$PY" - <<'PY'
import json
from pathlib import Path
p = Path("config.json")
hub = "/Users/kk/zzerp/data"
if p.exists():
    try:
        hub = json.loads(p.read_text(encoding="utf-8")).get("data_hub") or hub
    except Exception:
        pass
print(hub)
PY
}

HUB="$(resolve_hub)"
CRED="${HUB}/_系统/gjp_main_account.local.json"
SESS="${HUB}/_系统/gjp_web_session.local.json"

ensure_cred() {
  if [[ ! -f "$CRED" ]]; then
    echo "[FAIL] 缺少主账号凭据：$CRED" >&2
    echo "       密码只存本机 ignore 文件；见 docs/guanjiapo-api.md §1" >&2
    exit 2
  fi
  chmod 600 "$CRED" 2>/dev/null || true
  if [[ -f "$SESS" ]]; then
    chmod 600 "$SESS" 2>/dev/null || true
  fi
  local mode
  mode="$(stat -f '%Lp' "$CRED" 2>/dev/null || stat -c '%a' "$CRED" 2>/dev/null || echo '?')"
  echo "[CRED] path=$CRED mode=${mode} (expect 600)"
  GJP_CRED_PATH="$CRED" "$PY" - <<'PY'
import json, os
from pathlib import Path
raw = json.loads(Path(os.environ["GJP_CRED_PATH"]).read_text(encoding="utf-8"))
phone = str(raw.get("phone") or raw.get("mobile") or "").strip()
role = str(raw.get("role") or raw.get("user_name") or "").strip()
has_pw = bool(str(raw.get("password") or "").strip())
print(f"[CRED] phone={phone or '?'} role={role or '?'} password_present={has_pw}")
if not phone or not has_pw:
    raise SystemExit("凭据缺 phone 或 password 字段")
PY
}

print_checks() {
  echo "[CHECK] 三校验（对照 docs/guanjiapo-api.md §5；偏差>5% 报警）"
  "$PY" - <<'PY'
from zezong.config import load_config
from zezong.erp_store import ErpStore

BASE_KIT = 197
BASE_AR_N = 616
BASE_AR_AMT = 51_757_877.97
BASE_DUE = 2
BASE_DOC = {"XSDD2607290005", "XSDD2607290006"}

s = ErpStore(load_config())
kit = s.kitting_shortage_report()
ar = s.ar_collection_list()
due = s.delivery_risk_report()
kit_n = int(kit.get("total_short_skus") or 0)
ar_n = int(ar.get("overdue_partners") or 0)
ar_amt = float(ar.get("overdue_amt_sum") or 0)
due_n = int(due.get("overdue_n") or 0)
docs = [i.get("doc_no") for i in (due.get("items") or []) if isinstance(i, dict) and i.get("risk") == "overdue"]

def pct(cur, base):
    if not base:
        return 0.0
    return abs(cur - base) / abs(base) * 100.0

warn = []
if pct(kit_n, BASE_KIT) > 5:
    warn.append(f"齐套 {kit_n} vs 基准 {BASE_KIT} 偏差>{5}%")
if pct(ar_n, BASE_AR_N) > 5:
    warn.append(f"应收户数 {ar_n} vs 基准 {BASE_AR_N} 偏差>{5}%")
if pct(ar_amt, BASE_AR_AMT) > 5:
    warn.append(f"应收金额 {ar_amt:.2f} vs 基准 {BASE_AR_AMT:.2f} 偏差>{5}%")
if pct(due_n, BASE_DUE) > 5:
    warn.append(f"交期逾期 {due_n} vs 基准 {BASE_DUE} 偏差>{5}%")

print(f"  齐套缺料货号: {kit_n}  (基准 {BASE_KIT})")
print(f"  应收超期: {ar_n} 家 / {ar_amt:,.2f} 元  (基准 616 家 / ≈51,757,877.97)")
print(f"  交期逾期: {due_n} 单 {docs}  (基准 2: XSDD2607290005/0006)")
if warn:
    print("[ALERT] 偏差>5% → " + "；".join(warn))
    print("        先查会话/同步水位，禁止凭记忆改接口。见 docs/guanjiapo-api.md")
else:
    print("[CHECK] 与 2026-12-09 基准偏差均 ≤5%")
PY
}

CHECK_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --check-only|-n) CHECK_ONLY=1 ;;
    -h|--help)
      sed -n '1,20p' "$0"
      exit 0
      ;;
  esac
done

ensure_cred

if [[ "$CHECK_ONLY" == "1" ]]; then
  print_checks
  exit 0
fi

echo "[SYNC] wrapping scripts/run_gjp_auto_sync_1730.sh (GJP_SYNC_FORCE=1)"
export GJP_SYNC_FORCE=1
set +e
bash "${ROOT}/scripts/run_gjp_auto_sync_1730.sh"
SYNC_RC=$?
set -e

print_checks

if [[ "$SYNC_RC" -ne 0 ]]; then
  echo "[FAIL] sync rc=${SYNC_RC}；见 /tmp/gjp_auto_sync.log 与 ${HUB}/_系统/sync_alert.json" >&2
  exit "$SYNC_RC"
fi

echo "[OK] sync-guanjiapo done. 说明书: docs/guanjiapo-api.md"
exit 0
