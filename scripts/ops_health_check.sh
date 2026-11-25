#!/usr/bin/env bash
# 泽众运维一键巡检 (ZZ-142)
#
# 检查: 公网 erp / zzjt / 应用站 HTTP、新 VPS 服务、管家婆同步水位(今日销售/出库)、
#       隧道子域 gen / wechat-ai / zzerp；输出白话健康报告。
#
# 用法:
#   bash scripts/ops_health_check.sh
#   OPS_SKIP_SSH=1 bash scripts/ops_health_check.sh
#   OPS_SKIP_LOCAL_DB=1 bash scripts/ops_health_check.sh
#
# 环境变量:
#   NEW_VPS_HOST / ZZERP_VPS_HOST  默认 vps-new (生产 72.60.232.173)
#   NEW_IP                         源站 IP, 默认 72.60.232.173
#   ZZERP_DATA_HUB                 本机资料库根 (默认读 config.json data_hub)
#   OPS_SKIP_SSH / OPS_SKIP_LOCAL_DB / OPS_SKIP_ORIGIN  设 1 跳过
#
# 约束: 零密钥入库; 不改 Cloudflare DNS / 橙云; 旧机勿当生产。
# 退出码: 0 = OK 或仅 WARN; 1 = 有 FAIL
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

VPS_HOST="${NEW_VPS_HOST:-${ZZERP_VPS_HOST:-vps-new}}"
NEW_IP="${NEW_IP:-72.60.232.173}"
VPS_ROOT="${ZZERP_VPS_ROOT:-/srv/zzerp}"
REMOTE_SYS="${VPS_ROOT}/data/_系统"
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=12)
CURL_OPTS=(-sS --connect-timeout 5 --max-time 8)

FAILS=0
WARNS=0
INFOS=0

now_shanghai() { TZ=Asia/Shanghai date '+%Y-%m-%d %H:%M:%S %Z'; }
today_shanghai() { TZ=Asia/Shanghai date '+%Y-%m-%d'; }

mark() {
  local level="$1"
  shift
  local text="$*"
  case "${level}" in
    FAIL)
      FAILS=$((FAILS + 1))
      printf '[FAIL] %s\n' "${text}"
      ;;
    WARN)
      WARNS=$((WARNS + 1))
      printf '[WARN] %s\n' "${text}"
      ;;
    INFO)
      INFOS=$((INFOS + 1))
      printf '[INFO] %s\n' "${text}"
      ;;
    OK)
      printf '[OK]   %s\n' "${text}"
      ;;
    *)
      printf '       %s\n' "${text}"
      ;;
  esac
}

http_code() {
  # GET only (erp upstream often returns 501 for HEAD). Retry once on 000/empty.
  local url="$1"
  shift || true
  local code="" attempt
  for attempt in 1 2; do
    if [[ $# -gt 0 ]]; then
      code="$(curl "${CURL_OPTS[@]}" "$@" -o /dev/null -w '%{http_code}' "${url}" 2>/dev/null || true)"
    else
      code="$(curl "${CURL_OPTS[@]}" -o /dev/null -w '%{http_code}' "${url}" 2>/dev/null || true)"
    fi
    if [[ -n "${code}" && "${code}" != "000" ]]; then
      break
    fi
  done
  printf '%s' "${code:-000}"
}

ssh_ok() {
  local i
  for i in 1 2 3; do
    if ssh "${SSH_OPTS[@]}" "${VPS_HOST}" "true" 2>/dev/null; then
      return 0
    fi
    sleep 2
  done
  return 1
}

resolve_data_hub() {
  if [[ -n "${ZZERP_DATA_HUB:-}" ]]; then
    printf '%s' "${ZZERP_DATA_HUB}"
    return
  fi
  if [[ -f "${ROOT}/config.json" ]] && command -v python3 >/dev/null 2>&1; then
    local hub
    hub="$(python3 -c "
import json,sys
try:
  d=json.load(open(sys.argv[1],encoding='utf-8'))
  print(d.get('data_hub') or '')
except Exception:
  print('')
" "${ROOT}/config.json" 2>/dev/null || true)"
    if [[ -n "${hub}" ]]; then
      printf '%s' "${hub}"
      return
    fi
  fi
  printf '%s' "/Users/kk/zzerp/data"
}

read_sync_meta() {
  # prints: at|ok   (no secrets)
  local path="$1"
  if [[ ! -f "${path}" ]] || ! command -v python3 >/dev/null 2>&1; then
    printf '|'
    return
  fi
  python3 -c "
import json,sys
try:
  d=json.load(open(sys.argv[1],encoding='utf-8'))
  at=str(d.get('at') or '')
  ok=d.get('ok')
  ok_s='true' if ok is True else ('false' if ok is False else str(ok or ''))
  # strip pipes
  at=at.replace('|', '/')
  ok_s=ok_s.replace('|', '/')
  print(at+'|'+ok_s)
except Exception:
  print('|')
" "${path}" 2>/dev/null || printf '|'
}

query_db_waterline() {
  # stdout: max_doc|max_created|so_cnt|so_amt|out_cnt|out_amt
  local db="$1"
  local today="$2"
  sqlite3 "${db}" "
SELECT
  IFNULL((SELECT MAX(doc_date) FROM documents),''),
  IFNULL((SELECT MAX(created_at) FROM documents),''),
  IFNULL((SELECT COUNT(*) FROM documents WHERE doc_type='so'
          AND (doc_date='${today}' OR substr(created_at,1,10)='${today}')),0),
  IFNULL((SELECT ROUND(SUM(IFNULL(total_amt,0)),2) FROM documents WHERE doc_type='so'
          AND (doc_date='${today}' OR substr(created_at,1,10)='${today}')),0),
  IFNULL((SELECT COUNT(*) FROM documents WHERE doc_type='outbound'
          AND (doc_date='${today}' OR substr(created_at,1,10)='${today}')),0),
  IFNULL((SELECT ROUND(SUM(IFNULL(total_amt,0)),2) FROM documents WHERE doc_type='outbound'
          AND (doc_date='${today}' OR substr(created_at,1,10)='${today}')),0);
" 2>/dev/null || echo "|||||"
}

judge_waterline() {
  local label="$1"
  local max_doc="$2"
  local max_created="$3"
  local so_cnt="$4"
  local so_amt="$5"
  local out_cnt="$6"
  local out_amt="$7"
  local sync_at="$8"
  local sync_ok="$9"
  local today="${10}"

  mark NOTE "${label}: max_doc=${max_doc:-?} max_created=${max_created:-?}"
  mark NOTE "${label}: today so=${so_cnt:-0}/${so_amt:-0}; outbound=${out_cnt:-0}/${out_amt:-0}"
  if [[ -n "${sync_at:-}" ]]; then
    mark NOTE "${label}: last_auto_sync=${sync_at} ok=${sync_ok:-?}"
  fi

  if [[ -z "${max_doc:-}" ]]; then
    mark FAIL "${label} cannot read document waterline"
    return
  fi
  if [[ "${max_doc}" < "${today}" ]]; then
    mark WARN "${label} max business day ${max_doc} older than today ${today}"
  else
    mark OK "${label} business day is today (${today})"
  fi
  if [[ "${so_cnt:-0}" == "0" && "${out_cnt:-0}" == "0" ]]; then
    mark WARN "${label} no so/outbound today (idle day or sync lag)"
  else
    mark OK "${label} has sales or outbound today"
  fi
  if [[ -n "${sync_ok:-}" && "${sync_ok}" != "true" && "${sync_ok}" != "1" ]]; then
    mark WARN "${label} last_auto_sync.ok=${sync_ok}"
  fi
}

code_allowed() {
  local code="$1"
  shift
  local a
  for a in "$@"; do
    if [[ "${code}" == "${a}" ]]; then
      return 0
    fi
  done
  return 1
}

# ========== start ==========
TODAY="$(today_shanghai)"
echo "=================================================="
echo " ZZERP ops health  -  $(now_shanghai)"
echo " origin ${NEW_IP}  -  SSH ${VPS_HOST}"
echo "=================================================="
echo

# --- 1) public sites ---
echo "==> 1) public HTTP"
echo "【公网站点】"

check_site() {
  local note="$1"
  local url="$2"
  shift 2
  local code
  code="$(http_code "${url}")"
  if code_allowed "${code}" "$@"; then
    mark OK "${note} ${url} -> ${code}"
  elif [[ "${code}" == "000" ]]; then
    # APer / 出口抖动常见; 源站 --resolve 段另证
    mark WARN "${note} ${url} -> 000 (probe timeout; retry later)"
  else
    mark FAIL "${note} ${url} -> ${code} (expect $*)"
  fi
}

check_site "ERP" "https://erp.zzjt.net/" 200
check_site "Seal zz" "https://zz.zzjt.net/" 200 301 302
check_site "zzjt apex" "https://zzjt.net/" 200 301 302 307
check_site "zzjt www" "https://www.zzjt.net/" 200 301 302 307
check_site "app rbjt" "https://rbjtglobal.com/" 200 301 302 307
check_site "app jev" "https://jev.zzjt.net/" 200 301 302
check_site "app yijian" "https://yijian.zzjt.net/" 200 301 302

for host in erp.zzjt.net zzjt.net; do
  code="$(http_code "http://${host}/")"
  if [[ "${code}" == "301" || "${code}" == "302" ]]; then
    mark OK "HTTP redirect ${host} -> ${code}"
  else
    mark WARN "HTTP http://${host}/ -> ${code} (expect 301/302)"
  fi
done

if [[ "${OPS_SKIP_ORIGIN:-0}" != "1" ]]; then
  ocode="$(http_code "https://erp.zzjt.net/" --resolve "erp.zzjt.net:443:${NEW_IP}" -k)"
  if [[ "${ocode}" == "200" ]]; then
    mark OK "origin erp ${NEW_IP} HTTPS ${ocode}"
  elif [[ "${ocode}" == "000" ]]; then
    mark WARN "origin erp ${NEW_IP} HTTPS 000 (direct probe timeout; public path may still be OK)"
  else
    mark FAIL "origin erp ${NEW_IP} HTTPS ${ocode} (expect 200)"
  fi
fi

# --- 2) VPS services ---
echo
echo "==> 2) VPS services (${VPS_HOST})"
echo "【VPS ${VPS_HOST} / ${NEW_IP}】"

if [[ "${OPS_SKIP_SSH:-0}" == "1" ]]; then
  mark INFO "SSH skipped (OPS_SKIP_SSH=1)"
else
  if ! ssh_ok; then
    mark FAIL "SSH ${VPS_HOST} unreachable (BatchMode, 3 tries)"
  else
    remote_out="$(ssh "${SSH_OPTS[@]}" "${VPS_HOST}" "bash -s" <<'REMOTE' || true
set +e
z=$(systemctl is-active zzerp 2>/dev/null || true); echo "zzerp=${z:-missing}"
n=$(systemctl is-active nginx 2>/dev/null || true); echo "nginx=${n:-missing}"
if command -v pm2 >/dev/null 2>&1; then
  pm2 jlist 2>/dev/null | python3 -c '
import sys,json
try:
  d=json.load(sys.stdin)
  for x in d:
    print("pm2_%s=%s"%(x.get("name"), (x.get("pm2_env") or {}).get("status")))
except Exception:
  print("pm2=parse_error")
' 2>/dev/null || echo "pm2=unavailable"
else
  echo "pm2=missing"
fi
DB=/srv/zzerp/data/_系统/zezong_erp.db
if [[ -f "$DB" ]]; then echo "db=present"; else echo "db=missing"; fi
REMOTE
)"
    while IFS= read -r line; do
      [[ -z "${line}" ]] && continue
      case "${line}" in
        zzerp=active) mark OK "systemd zzerp=active" ;;
        zzerp=*) mark FAIL "systemd zzerp=${line#zzerp=}" ;;
        nginx=active) mark OK "systemd nginx=active" ;;
        nginx=*) mark WARN "systemd nginx=${line#nginx=}" ;;
        pm2_zzjt=online) mark OK "pm2 zzjt=online" ;;
        pm2_zzjt=*) mark WARN "pm2 zzjt=${line#pm2_zzjt=}" ;;
        pm2_web-rbjtglobal=online) mark OK "pm2 web-rbjtglobal=online" ;;
        pm2_web-rbjtglobal=*) mark WARN "pm2 web-rbjtglobal=${line#pm2_web-rbjtglobal=}" ;;
        pm2=*) mark INFO "pm2 ${line#pm2=}" ;;
        db=present) mark OK "db file present under ${REMOTE_SYS}" ;;
        db=missing) mark FAIL "db file missing under ${REMOTE_SYS}" ;;
        *) mark NOTE "${line}" ;;
      esac
    done <<<"${remote_out}"
  fi
fi

# --- 3) sync waterline ---
echo
echo "==> 3) GJP sync waterline (today so/outbound)"
echo "【管家婆同步水位 today=${TODAY}】"

HUB="$(resolve_data_hub)"
LOCAL_DB="${HUB}/_系统/zezong_erp.db"
LOCAL_SYNC="${HUB}/_系统/last_auto_sync.json"

if [[ "${OPS_SKIP_LOCAL_DB:-0}" != "1" ]]; then
  if command -v sqlite3 >/dev/null 2>&1 && [[ -f "${LOCAL_DB}" ]]; then
    IFS='|' read -r max_doc max_created so_cnt so_amt out_cnt out_amt <<<"$(query_db_waterline "${LOCAL_DB}" "${TODAY}")"
    IFS='|' read -r sync_at sync_ok <<<"$(read_sync_meta "${LOCAL_SYNC}")"
    judge_waterline "local" "${max_doc}" "${max_created}" "${so_cnt}" "${so_amt}" "${out_cnt}" "${out_amt}" "${sync_at}" "${sync_ok}" "${TODAY}"
  else
    mark WARN "local db unread (${LOCAL_DB})"
  fi
else
  mark INFO "local db skipped (OPS_SKIP_LOCAL_DB=1)"
fi

if [[ "${OPS_SKIP_SSH:-0}" != "1" ]]; then
  vps_db_ok=0
  for _try in 1 2 3; do
    if ssh "${SSH_OPTS[@]}" "${VPS_HOST}" "test -f ${REMOTE_SYS}/zezong_erp.db" 2>/dev/null; then
      vps_db_ok=1
      break
    fi
    sleep 2
  done
  if [[ "${vps_db_ok}" -eq 1 ]]; then
    # VPS 通常无 sqlite3 CLI；python3 只读查水位 + last_auto_sync
    vps_pack="$(ssh "${SSH_OPTS[@]}" "${VPS_HOST}" \
      "TODAY='${TODAY}' DB='${REMOTE_SYS}/zezong_erp.db' SYNC='${REMOTE_SYS}/last_auto_sync.json' python3 -c '
import os, sqlite3, json
db=os.environ[\"DB\"]; today=os.environ[\"TODAY\"]; sync=os.environ.get(\"SYNC\",\"\")
con=sqlite3.connect(db); c=con.cursor()
def one(sql, args=()):
    c.execute(sql, args); r=c.fetchone(); return \"\" if r is None or r[0] is None else r[0]
md=one(\"SELECT MAX(doc_date) FROM documents\")
mc=one(\"SELECT MAX(created_at) FROM documents\")
q=\"SELECT COUNT(*), ROUND(SUM(IFNULL(total_amt,0)),2) FROM documents WHERE doc_type=? AND (doc_date=? OR substr(created_at,1,10)=?)\"
c.execute(q, (\"so\", today, today)); so_cnt, so_amt = c.fetchone(); so_amt = so_amt or 0
c.execute(q, (\"outbound\", today, today)); out_cnt, out_amt = c.fetchone(); out_amt = out_amt or 0
at=ok=\"\"
try:
  d=json.load(open(sync, encoding=\"utf-8\"))
  at=str(d.get(\"at\") or \"\").replace(\"|\",\"/\")
  v=d.get(\"ok\"); ok=\"true\" if v is True else (\"false\" if v is False else str(v or \"\"))
except Exception:
  pass
print(\"|\".join(str(x) for x in (md,mc,so_cnt,so_amt,out_cnt,out_amt,at,ok)))
con.close()
'" 2>/dev/null || echo "|||||||")"
    IFS='|' read -r vmax_doc vmax_created vso_cnt vso_amt vout_cnt vout_amt vps_sync_at vps_sync_ok <<<"${vps_pack}"
    judge_waterline "VPS" "${vmax_doc}" "${vmax_created}" "${vso_cnt}" "${vso_amt}" "${vout_cnt}" "${vout_amt}" "${vps_sync_at}" "${vps_sync_ok}" "${TODAY}"
  else
    mark WARN "VPS db unreachable; skip online waterline"
  fi
fi

# --- 4) tunnel subdomains ---
echo
echo "==> 4) tunnel subdomains (gen / wechat-ai / zzerp)"
echo "【隧道子域】"

for host in gen.zzjt.net wechat-ai.zzjt.net zzerp.zzjt.net; do
  code="$(http_code "https://${host}/")"
  case "${code}" in
    200|301|302|307) mark OK "tunnel https://${host}/ -> ${code} (root live)" ;;
    404) mark WARN "tunnel https://${host}/ -> 404 (known catch-all, not 503)" ;;
    503) mark FAIL "tunnel https://${host}/ -> 503 (bad)" ;;
    *) mark WARN "tunnel https://${host}/ -> ${code}" ;;
  esac
done

# --- summary ---
echo
echo "==> plain-language summary"
echo "【白话总结】"
if [[ "${FAILS}" -eq 0 && "${WARNS}" -eq 0 ]]; then
  summary="整体健康: 公网主站、新 VPS 服务、同步水位均正常; 隧道子域无告警。"
  result="OK"
elif [[ "${FAILS}" -eq 0 ]]; then
  summary="主路径可用, 但有 ${WARNS} 条提醒(常见: 今日零单、或隧道子域仍 404)。按 WARN 逐项看即可。"
  result="WARN"
else
  summary="有 ${FAILS} 项失败、${WARNS} 条提醒 -- 优先修 FAIL (erp/官网打不开、VPS 服务挂、源站不可达)。"
  result="FAIL"
fi
printf '%s\n' "${summary}"
echo "(未改 Cloudflare DNS; 未回显 Token/密码。)"
echo
echo "RESULT: ${result}  (FAIL=${FAILS} WARN=${WARNS} INFO=${INFOS})"
echo "run: bash scripts/ops_health_check.sh"

if [[ "${FAILS}" -gt 0 ]]; then
  exit 1
fi
exit 0
