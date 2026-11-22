#!/usr/bin/env bash
# 只跑只读/准备步骤：01、02、20、30、40、50、60 — 不改 DNS
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=00_env.sh
source "$DIR/00_env.sh"

OVERALL=OK
LOG_DIR="${STATE_DIR}/safe_runs"
mkdir -p "$LOG_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
SUMMARY="${LOG_DIR}/summary_${STAMP}.txt"
: >"$SUMMARY"

run_one() {
  local script="$1"
  local name
  name="$(basename "$script")"
  echo
  echo "############################################################"
  echo "## $name"
  echo "############################################################"
  local out rc result
  out="${LOG_DIR}/${STAMP}_${name}.log"
  set +e
  bash "$script" 2>&1 | tee "$out"
  rc=${PIPESTATUS[0]}
  set -e
  result="$(grep -E '^RESULT: ' "$out" | tail -n1 | awk '{print $2}')"
  result="${result:-UNKNOWN}"
  echo "$name rc=$rc $result" | tee -a "$SUMMARY"
  case "$result" in
    OK) ;;
    NEED_INPUT)
      if [[ "$OVERALL" == "OK" ]]; then OVERALL=NEED_INPUT; fi
      ;;
    *)
      OVERALL=FAIL
      ;;
  esac
}

echo "migrate_vps safe run @ $STAMP"
echo_kv "NEW_IP" "$NEW_IP"
echo_kv "OLD_IP" "$OLD_IP"
echo_kv "TOKEN_FILE" "$CF_TOKEN_FILE"
echo "不改 DNS。日志: $LOG_DIR"

run_one "$DIR/01_verify_token.sh"
run_one "$DIR/02_check_erp_zz.sh"
run_one "$DIR/20_einherit_probe.sh"
run_one "$DIR/30_find_node_modules.sh"
run_one "$DIR/40_backup_status.sh"
run_one "$DIR/50_find_app_tradedocs.sh"
run_one "$DIR/60_acceptance.sh"

echo
echo "==> 汇总"
cat "$SUMMARY"
echo "完整日志目录: $LOG_DIR"
migrate_result "$OVERALL"
[[ "$OVERALL" == "OK" || "$OVERALL" == "NEED_INPUT" ]]
