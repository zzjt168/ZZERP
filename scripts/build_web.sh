#!/usr/bin/env bash
# 构建新版网页端（web/ · Vite）→ web/dist，挂载路径 /web/（由 zezong/web_mount.py 在 :8765 上只读托管）。
#
# 用法：
#   bash scripts/build_web.sh            # 安装依赖（如需）+ 构建
#   bash scripts/build_web.sh --test     # 构建前先跑 npm test
#   WEB_BASE=/web/ bash scripts/build_web.sh   # 默认 /web/；本地 dev 不走这里（npm run dev 仍是 /）
#
# 退出码：0 成功；2 本机没有 node/npm（调用方可据此跳过）；其它非 0 = 构建/测试失败。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WEB="$ROOT/web"
BASE="${WEB_BASE:-/web/}"

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "build_web: 本机没有 node/npm，无法构建新版网页端（请在装了 node 18+ 的机器上运行）" >&2
  exit 2
fi
[[ -f "$WEB/package.json" ]] || { echo "build_web: 找不到 $WEB/package.json" >&2; exit 1; }

cd "$WEB"
echo "==> node $(node -v) / npm $(npm -v)；base=${BASE}"

if [[ ! -d node_modules || package-lock.json -nt node_modules/.package-lock.json ]]; then
  echo "==> npm ci"
  npm ci --no-audit --no-fund
fi

if [[ "${1:-}" == "--test" ]]; then
  echo "==> npm test"
  npm test
fi

echo "==> vite build（VITE_BASE=${BASE}）"
VITE_BASE="$BASE" npm run build

# 自检：产物必须是按 /web/ 构建的，否则线上资源路径全错
if ! grep -q "src=\"${BASE}assets/" dist/index.html; then
  echo "build_web: dist/index.html 里的资源路径不是 ${BASE}assets/，构建基路径不对" >&2
  exit 1
fi
echo "==> 完成：$WEB/dist（$(find dist -type f | wc -l | tr -d ' ') 个文件，$(du -sh dist | cut -f1)）"
