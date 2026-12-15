#!/usr/bin/env bash
# ZZCoder 编程中心后端 → vps-new 部署（生产实际用法，不依赖 Cloudflare 隧道）
#
# 为什么不用隧道：本机 APer 假 IP/TUN 模式下 SRV 解析不通，cloudflared 建新连接会永久卡在
# edge discovery（见 KNOWN_ISSUES.md E1）。所以后端直接跑在 vps-new，nginx 按路径反代。
#
# 用法：
#   bash scripts/zzcoder-vps-deploy.sh                  # 全量：同步代码 → npm install → 重启 → 自检
#   bash scripts/zzcoder-vps-deploy.sh --code-only      # 只同步代码 + 重启（依赖没变时用，最快）
#   ZZCODER_HOST=vps-new-via-vps bash scripts/zzcoder-vps-deploy.sh   # 换 SSH 目标（默认自动挑）
#
# 环境变量：
#   ZZCODER_HOST   默认：先试 vps-new（直连），失败退 vps-new-via-vps（ProxyJump vps）
#   ZZCODER_ROOT   远端目录，默认 /srv/zzcoder
#   ZZCODER_UNIT   systemd 单元名，默认 zzcoder
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

REMOTE_ROOT="${ZZCODER_ROOT:-/srv/zzcoder}"
UNIT="${ZZCODER_UNIT:-zzcoder}"
CODE_ONLY=0
[[ "${1:-}" == "--code-only" ]] && CODE_ONLY=1

pick_host() {
  if [[ -n "${ZZCODER_HOST:-}" ]]; then echo "$ZZCODER_HOST"; return; fi
  if ssh -o ConnectTimeout=6 -o BatchMode=yes vps-new 'true' 2>/dev/null; then echo vps-new; return; fi
  if ssh -o ConnectTimeout=8 -o BatchMode=yes vps-new-via-vps 'true' 2>/dev/null; then echo vps-new-via-vps; return; fi
  echo "" 2>/dev/null
}
HOST="$(pick_host)"
[[ -n "$HOST" ]] || { echo "找不到可用的 SSH 目标（vps-new / vps-new-via-vps）" >&2; exit 2; }
echo "==> 目标：${HOST}:${REMOTE_ROOT}"

# 1) 本机打一个最小包（不含 dist / node_modules，远端正则只装 3 个运行时依赖）
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/zzcoder-stage.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT
cp -R web/src/server "$STAGE/server"
cat > "$STAGE/index.js" <<'JS'
// 入口：真正的实现在 server/index.js（与本地开发同款，不 fork 代码）
import './server/index.js';
JS
cat > "$STAGE/package.json" <<'JSON'
{
  "name": "zzcoder-server",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "dependencies": {
    "express": "^5.3.0",
    "uuid": "^14.0.3",
    "ws": "^8.23.2"
  }
}
JSON

# 2) 同步（保留远端 node_modules / package-lock.json）
ssh -o ConnectTimeout=10 "$HOST" "mkdir -p '$REMOTE_ROOT'"
rsync -az --delete \
  --exclude 'node_modules' --exclude 'package-lock.json' \
  -e "ssh -o ConnectTimeout=10" \
  "$STAGE"/ "$HOST:$REMOTE_ROOT/"
echo "==> 代码已同步"

# 3) 依赖 + systemd
if [[ "$CODE_ONLY" == "0" ]]; then
  ssh -o ConnectTimeout=10 "$HOST" "cd '$REMOTE_ROOT' && npm install --omit=dev --no-audit --no-fund 2>&1 | tail -3"
fi

ssh -o ConnectTimeout=10 "$HOST" "bash -s" <<EOF
set -e
if [[ ! -f /etc/systemd/system/${UNIT}.service ]]; then
  cat > /etc/systemd/system/${UNIT}.service <<UNIT
[Unit]
Description=ZZCoder 编程中心后端 (:8770)
After=network.target

[Service]
Type=simple
WorkingDirectory=${REMOTE_ROOT}
ExecStart=/usr/bin/node ${REMOTE_ROOT}/index.js
Environment=ZZCODER_PORT=8770
Environment=NODE_ENV=production
Restart=always
RestartSec=3
StandardOutput=append:/var/log/zzcoder.log
StandardError=append:/var/log/zzcoder.log

[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable ${UNIT} >/dev/null 2>&1 || true
  echo "==> 已安装 systemd 单元 ${UNIT}.service"
fi
systemctl restart ${UNIT}
sleep 2
systemctl is-active ${UNIT}
EOF

# 4) 自检（本机 → 公网，走 nginx 反代，才算真通）
echo "==> 自检"
curl -s -m 10 https://erp.zzjt.net/zzcoder-api/health -w ' [health %{http_code}]\n' || true
curl -s -m 10 https://erp.zzjt.net/zzcoder-api/api/node/list -w ' [nodes %{http_code}]\n' || true
echo "==> 完成。WS 验证：wss://erp.zzjt.net/zzcoder-api/ws?nodeId=x 应返回 type=welcome"
