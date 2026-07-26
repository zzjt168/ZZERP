#!/usr/bin/env bash
# 打苹果安装包（IPA）到 dist/ios/，并尽量装到已连接的 iPhone
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"
cd "$ROOT/mobile/ios-seal"

SEALS_SRC="$ROOT/zezong/static/seals"
ASSETS="ZezongSeal/Assets.xcassets"
for f in "$SEALS_SRC"/*.png; do
  id=$(basename "$f" .png)
  dir="$ASSETS/${id}.imageset"
  mkdir -p "$dir"
  cp "$f" "$dir/${id}.png"
  printf '%s\n' "{\"images\":[{\"filename\":\"${id}.png\",\"idiom\":\"universal\",\"scale\":\"1x\"},{\"idiom\":\"universal\",\"scale\":\"2x\"},{\"idiom\":\"universal\",\"scale\":\"3x\"}],\"info\":{\"author\":\"xcode\",\"version\":1}}" > "$dir/Contents.json"
done
mkdir -p ZezongSeal/Resources
cp "$SEALS_SRC/manifest.json" ZezongSeal/Resources/manifest.json 2>/dev/null || true
xcodegen generate

DIST="$ROOT/dist/ios"
ARCHIVE="$DIST/ZezongSeal.xcarchive"
EXPORT_DIR="$DIST/export"
mkdir -p "$DIST"
rm -rf "$ARCHIVE" "$EXPORT_DIR"

echo "→ 归档…"
xcodebuild -project ZezongSeal.xcodeproj -scheme ZezongSeal \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath "$ARCHIVE" \
  DEVELOPMENT_TEAM=5NPZM4GDHT \
  -allowProvisioningUpdates \
  archive | rg -n "ARCHIVE SUCCEEDED|ARCHIVE FAILED|error:" || true

test -d "$ARCHIVE" || { echo "归档失败"; exit 1; }

echo "→ 导出 IPA…"
xcodebuild -exportArchive \
  -archivePath "$ARCHIVE" \
  -exportPath "$EXPORT_DIR" \
  -exportOptionsPlist ExportOptions-development.plist \
  -allowProvisioningUpdates | rg -n "EXPORT SUCCEEDED|EXPORT FAILED|error:" || true

IPA=$(find "$EXPORT_DIR" -name '*.ipa' | head -1)
if [[ -z "${IPA:-}" ]]; then
  echo "IPA 导出失败（若账号只有开发证书，请用 scripts/install-seal-ios.sh 插线安装）"
  exit 1
fi
OUT="$DIST/泽众盖章扫描工具.ipa"
cp "$IPA" "$OUT"
ls -lh "$OUT"

# 同步说明
cat > "$DIST/安装说明.txt" <<'EOF'
泽众盖章扫描工具 · 苹果版安装说明
================================

登录账号（与安卓相同）
  用户：admin
  密码：zz123456

一、安卓销售（最简单）
  发：dist/android/泽众盖章扫描工具.apk
  手机点开安装即可（允许“未知应用”）。

二、苹果销售（苹果比安卓严格）
  方式 A（推荐，插数据线一次装好）：
    1. 员工 iPhone 用原装线连到这台 Mac
    2. 手机点“信任此电脑”
    3. 在 Mac 跑：bash scripts/install-seal-ios.sh
    4. 解锁手机，打开「泽众盖章扫描工具」登录

  方式 B（发本目录里的 .ipa）：
    - 仅对「已在苹果开发者账号登记过的手机」有效
    - 新手机要先登记设备号（UDID），再重新打包
    - 可用 Apple Configurator / 爱思助手等工具安装 IPA

注意：个人/普通开发者账号不能像安卓那样随便发一个包给全网安装。
若以后销售很多，可升级企业签或上架 App Store / 公司内测(TestFlight)。
EOF

echo "IPA=$OUT"

# 若已连 iPhone，顺带装上
UDID=$(xcrun xctrace list devices 2>/dev/null | grep 'iPhone' | grep -v Simulator | head -1 | grep -oE '[0-9A-F]{8}-[0-9A-F]{16}' | head -1 || true)
if [[ -n "${UDID:-}" ]]; then
  echo "检测到 iPhone $UDID，尝试直接安装…"
  bash "$ROOT/scripts/install-seal-ios.sh" || true
fi
echo "完成。"
