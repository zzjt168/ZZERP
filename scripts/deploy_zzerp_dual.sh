#!/usr/bin/env bash
# 泽众智管双端上映：本机 :8765 + VPS /srv/zzerp/
# 用法：bash scripts/deploy_zzerp_dual.sh
# 依赖：ssh Host「vps」可用；本机已跑 seal_mobile_server（可选）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STATIC_FILES=(
  zezong/static/gjp_web.html
  zezong/static/gjp_web.css
  zezong/static/gjp_web.js
)

echo "==> 校验静态文件"
for f in "${STATIC_FILES[@]}"; do
  test -f "$f" || { echo "missing $f"; exit 1; }
done

VPS_HOST="${ZZERP_VPS_HOST:-vps}"
VPS_ROOT="${ZZERP_VPS_ROOT:-/srv/zzerp}"
NEED_RESTART=0

echo "==> 同步到 VPS (${VPS_HOST}:${VPS_ROOT})"
if ssh -o BatchMode=yes -o ConnectTimeout=8 "$VPS_HOST" "test -d ${VPS_ROOT}/zezong/static"; then
  for f in "${STATIC_FILES[@]}"; do
    scp -o BatchMode=yes "$f" "${VPS_HOST}:${VPS_ROOT}/${f}"
  done
  # Python 改动才需要 restart；静态默认可不重启
  if [[ "${ZZERP_RESTART:-0}" == "1" ]]; then
    ssh -o BatchMode=yes "$VPS_HOST" "systemctl restart zzerp"
    NEED_RESTART=1
  fi
  echo "VPS: 静态已更新"
else
  echo "VPS: SSH 不可用（Host=${VPS_HOST}），跳过线上 scp"
fi

echo "==> 本机 :8765"
if curl -fsS -o /dev/null --connect-timeout 2 "http://127.0.0.1:8765/" 2>/dev/null; then
  echo "本机: 8765 在跑（静态 no-cache，强刷即可）"
else
  echo "本机: 8765 未检测到（Mac offline 时需稍后在本机补跑 python -m zezong.seal_mobile_server）"
fi

echo "==> 完成（restart=${NEED_RESTART}）。App 设置保持正式地址，下拉/关开 WebView 强刷可见。"
