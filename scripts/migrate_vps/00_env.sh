#!/usr/bin/env bash
# 公共变量（被其它脚本 source）。零密钥；Token 只从本机文件读。
# shellcheck disable=SC2034
set -euo pipefail

MIGRATE_VPS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$MIGRATE_VPS_DIR/../.." && pwd)"
STATE_DIR="${MIGRATE_STATE_DIR:-$MIGRATE_VPS_DIR/state}"
mkdir -p "$STATE_DIR"

# --- 生产 / 冷备 ---
NEW_IP="${NEW_IP:-72.60.232.173}"
OLD_IP="${OLD_IP:-31.220.60.129}"

# --- Cloudflare Zone IDs（公开标识，非密钥）---
ZZJT_ZONE_ID="${ZZJT_ZONE_ID:-bb3b61d5f5f93052e2ed27e24d18bcdc}"
RBJT_ZONE_ID="${RBJT_ZONE_ID:-f0783e8b3b03316569b0d069e56a746b}"
# einherit.cn 不在本 CF 账号（万网/阿里 NS）
EINHERIT_ZONE_ID="${EINHERIT_ZONE_ID:-}"

CF_API_BASE="${CF_API_BASE:-https://api.cloudflare.com/client/v4}"
CF_TOKEN_FILE="${CF_TOKEN_FILE:-$HOME/.config/cloudflare/api_token.local}"

# --- erp/zz 回滚原值（第2步改前隧道 CNAME）---
ERP_ROLLBACK_TYPE="CNAME"
ERP_ROLLBACK_CONTENT="bf312478-9542-47f5-b3f1-03c0bbd49e8d.cfargotunnel.com"
ZZ_ROLLBACK_TYPE="CNAME"
ZZ_ROLLBACK_CONTENT="72bfc0d1-b8c8-4337-8b3c-6be1c4a9f17e.cfargotunnel.com"

# 第2步切后 A 记录 ID（若 API 查不到可用此兜底）
ERP_A_RECORD_ID="${ERP_A_RECORD_ID:-63bfe42bbf9e7615a6c58f24792e60cc}"
ZZ_A_RECORD_ID="${ZZ_A_RECORD_ID:-8edf9592566c96a28a4a451b3e135cdc}"

# --- 路径 ---
VPS_ROOT="${VPS_ROOT:-/srv/zzerp}"
NGINX_SITES_AVAILABLE="${NGINX_SITES_AVAILABLE:-/etc/nginx/sites-available}"
NGINX_SITES_ENABLED="${NGINX_SITES_ENABLED:-/etc/nginx/sites-enabled}"
WEB_ROOT_ZZJT="${WEB_ROOT_ZZJT:-/var/www/zzjt.net}"
WEB_ROOT_RBJT="${WEB_ROOT_RBJT:-/var/www/rbjtglobal.com}"
LE_LIVE_DIR="${LE_LIVE_DIR:-/etc/letsencrypt/live}"
ROLLBACK_STATE_JSON="${ROLLBACK_STATE_JSON:-$STATE_DIR/rollback_state.json}"
HOSTS_PREVIEW_OK_MARKER="${HOSTS_PREVIEW_OK_MARKER:-$STATE_DIR/hosts_preview.ok}"
CUTOVER_CONFIRM_ENV="CONFIRM_CUTOVER"

# --- 常见扫路径 ---
NPM_SCAN_ROOTS=(
  /srv
  /var/www
  /opt
  /home
  "$VPS_ROOT"
  "$REPO_ROOT"
)
BACKUP_SCAN_ROOTS=(
  /srv
  /var/backups
  /root
  /home
  /tmp
  "$VPS_ROOT"
)
APP_SCAN_ROOTS=(
  /srv
  /opt
  /home
  /var/www
  "$REPO_ROOT"
  /Users/kk
)

# --- helpers ---
migrate_result() {
  # usage: migrate_result OK|FAIL|NEED_INPUT [message]
  local code="${1:-FAIL}"
  local msg="${2:-}"
  if [[ -n "$msg" ]]; then
    echo "$msg"
  fi
  echo "RESULT: $code"
}

load_cf_token() {
  if [[ -n "${CF_API_TOKEN:-}" ]]; then
    return 0
  fi
  if [[ ! -f "$CF_TOKEN_FILE" ]]; then
    echo "缺少 Cloudflare Token 文件: $CF_TOKEN_FILE" >&2
    echo "请放置只读 Token（chmod 600），勿提交仓库。" >&2
    return 1
  fi
  # 不回显；去除空白
  CF_API_TOKEN="$(tr -d '\n\r\t ' <"$CF_TOKEN_FILE")"
  export CF_API_TOKEN
  if [[ -z "$CF_API_TOKEN" ]]; then
    echo "Token 文件为空: $CF_TOKEN_FILE" >&2
    return 1
  fi
}

cf_api() {
  # usage: cf_api METHOD PATH [curl --data ...]
  local method="$1"
  local path="$2"
  shift 2
  load_cf_token || return 1
  curl -sS -X "$method" "${CF_API_BASE}${path}" \
    -H "Authorization: Bearer ${CF_API_TOKEN}" \
    -H "Content-Type: application/json" \
    "$@"
}

require_cmd() {
  local missing=0
  local c
  for c in "$@"; do
    if ! command -v "$c" >/dev/null 2>&1; then
      echo "缺少命令: $c" >&2
      missing=1
    fi
  done
  return "$missing"
}

echo_kv() {
  printf '%-28s %s\n' "$1" "$2"
}
