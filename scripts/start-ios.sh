#!/usr/bin/env bash
# 启动 Mac 手机服务 + 装/更新已连接 iPhone 上的泽众智管
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"
PORT="${1:-8765}"

# 1) 服务常驻
if curl -sf "http://127.0.0.1:${PORT}/api/users" >/dev/null 2>&1; then
  echo "手机服务已在跑 :${PORT}"
else
  # shellcheck disable=SC1091
  source .venv/bin/activate
  nohup python -u -m zezong.seal_mobile_server >>/tmp/zezong-seal-mobile.log 2>&1 &
  echo $! >/tmp/zezong-seal-mobile.pid
  sleep 1
  echo "服务已启动 pid=$(cat /tmp/zezong-seal-mobile.pid)"
fi

# 2) 找已配对 iPhone
DEV="$(xcrun devicectl list devices 2>/dev/null | awk '/iPhone/ && /available/ {print $3; exit}')"
if [[ -z "${DEV}" ]]; then
  echo "没找到已连接/已配对的 iPhone。请用数据线连上并解锁信任。"
  exit 1
fi
echo "设备 ${DEV}"

# 3) 编译并安装
PROJ="$ROOT/mobile/ios-zezong/ZezongZhiguan.xcodeproj"
DERIVED="$ROOT/mobile/ios-zezong/build"
xcodebuild -project "$PROJ" -scheme ZezongZhiguan -configuration Debug \
  -destination "id=${DEV}" \
  -derivedDataPath "$DERIVED" \
  DEVELOPMENT_TEAM=5NPZM4GDHT \
  build

APP="$(find "$DERIVED/Build/Products" -name '泽众智管.app' -type d | head -1)"
if [[ -z "$APP" ]]; then
  echo "编译产物未找到"
  exit 1
fi
xcrun devicectl device install app --device "$DEV" "$APP"
echo "已装到手机。请解锁手机打开「泽众智管」→ 进销存 → 商品列表。"
xcrun devicectl device process launch --device "$DEV" com.zezong.zhiguan 2>/dev/null || echo "若手机锁屏，请手动点开 App。"
