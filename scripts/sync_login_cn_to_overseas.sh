#!/usr/bin/env bash
# 登录密码库单向同步：国内主站（vps-cn）→ 海外备选（vps-new）。
#
# 为什么：登录库 `/srv/zzerp/data/_系统/zezong_login.local.json`（只存哈希）不在推库三文件里，
# 用户在设置页改密只落在当时服务该用户的那台机器。约定「改密只在国内主站发生，海外是备选」，
# 故障切换（DNS 切到海外）前先跑本脚本，让海外备选的密码和国内一致，用户改过的密码不会失效。
#
# 做什么：
#   1) 两台各自备份 zezong_login.local.json → *.bak.<时间戳>（权限 600）
#   2) 从国内读出，校验 JSON 结构（有 salt、hashes 非空），经本机 umask 077 临时文件传到海外
#   3) 海外以原属主 / 600 原子替换（先写 .new 再 mv），再比对两边 sha256 一致
#   不重启服务（登录库每次登录都会重读）。全程不打印文件内容 / 哈希。
#
# 用法：
#   bash scripts/sync_login_cn_to_overseas.sh            # 同步
#   ZZERP_SYNC_DRY_RUN=1 bash scripts/sync_login_cn_to_overseas.sh   # 只校验+备份对比，不替换
#
# 环境变量：NEW_CN_HOST（默认 vps-cn）NEW_OVERSEAS_HOST（默认 vps-new；直连失败自动试 vps-new-via-vps）
#          ZZERP_VPS_ROOT（默认 /srv/zzerp）
# 退出码：0 成功 | 1 前置/校验失败（海外未改动）| 2 替换后校验不一致（请人工处理，备份在海外 *.bak.*）
set -euo pipefail
umask 077

CN_HOST="${NEW_CN_HOST:-vps-cn}"
OS_HOST="${NEW_OVERSEAS_HOST:-vps-new}"
ROOT_DIR="${ZZERP_VPS_ROOT:-/srv/zzerp}"
F="${ROOT_DIR}/data/_系统/zezong_login.local.json"
DRY="${ZZERP_SYNC_DRY_RUN:-0}"
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=8 -o ServerAliveCountMax=3)
TS="$(date +%Y%m%d_%H%M%S)"
TMP="$(mktemp /tmp/zzlogin.XXXXXX)"
trap 'rm -f "$TMP"' EXIT

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

# 直连 vps-new 常被设备重置 / 中途卡死：未显式指定海外主机且存在 ProxyJump 别名 vps-new-via-vps 时，直接走别名（更稳）
if [[ -z "${NEW_OVERSEAS_HOST:-}" && "$OS_HOST" == "vps-new" ]]; then
  alias_host="$(ssh -G vps-new-via-vps 2>/dev/null | awk '$1=="hostname"{print $2; exit}')"
  if [[ -n "$alias_host" && "$alias_host" != "vps-new-via-vps" ]]; then
    log "海外走跳板别名 vps-new-via-vps"
    OS_HOST="vps-new-via-vps"
  fi
fi
ssh "${SSH_OPTS[@]}" "$OS_HOST" true 2>/dev/null || { echo "海外 ${OS_HOST} SSH 不可用，中止（未改动任何东西）" >&2; exit 1; }
ssh "${SSH_OPTS[@]}" "$CN_HOST" true || { echo "国内 ${CN_HOST} SSH 不可用，中止" >&2; exit 1; }

REMOTE_BACKUP="set -e; f='${F}'; test -s \"\$f\"; cp -p \"\$f\" \"\$f.bak.${TS}\"; chmod 600 \"\$f.bak.${TS}\""
log "1) 备份两台登录库（.bak.${TS}，600）"
ssh "${SSH_OPTS[@]}" "$CN_HOST" "$REMOTE_BACKUP"
ssh "${SSH_OPTS[@]}" "$OS_HOST" "$REMOTE_BACKUP"

log "2) 读取国内登录库并校验结构（不打印内容）"
ssh "${SSH_OPTS[@]}" "$CN_HOST" "cat '${F}'" >"$TMP"
python3 - "$TMP" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
assert isinstance(d, dict) and d.get("salt") and isinstance(d.get("hashes"), dict) and d["hashes"], "登录库结构不对（缺 salt / hashes）"
print(f"    账号条目数={len(d['hashes'])}")
PY

if [[ "$DRY" == "1" ]]; then
  log "DRY_RUN：校验与备份完成，未替换海外"
  exit 0
fi

log "3) 传到海外并原子替换（保持原属主、600）"
REMOTE_INSTALL="set -e; f='${F}'; n=\"\$f.new\"; cat >\"\$n\"; python3 -c \"import json,sys;d=json.load(open(sys.argv[1],encoding='utf-8'));assert d.get('salt') and d.get('hashes')\" \"\$n\"; chmod --reference=\"\$f\" \"\$n\" 2>/dev/null || chmod 600 \"\$n\"; chown --reference=\"\$f\" \"\$n\" 2>/dev/null || true; chmod 600 \"\$n\"; mv -f \"\$n\" \"\$f\""
if ! ssh "${SSH_OPTS[@]}" "$OS_HOST" "$REMOTE_INSTALL" <"$TMP"; then
  echo "海外替换失败；原文件应保持不变，备份在海外 ${F}.bak.${TS}" >&2
  exit 1
fi

A="$(ssh "${SSH_OPTS[@]}" "$CN_HOST" "sha256sum '${F}' | cut -d' ' -f1")"
B="$(ssh "${SSH_OPTS[@]}" "$OS_HOST" "sha256sum '${F}' | cut -d' ' -f1")"
if [[ "$A" != "$B" ]]; then
  echo "同步后 sha256 不一致（国内 vs 海外）！海外备份：${F}.bak.${TS}，请人工核对" >&2
  exit 2
fi
log "完成：海外登录库已与国内一致（sha256 一致；备份后缀 .bak.${TS}）"
