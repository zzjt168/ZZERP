#!/usr/bin/env bash
# Install ContractScan & eSign & Seal (commercial iOS) — no company seals bundled.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"
cd "$ROOT/mobile/ios-seal"
xcodegen generate

UDID=$(xcrun xctrace list devices 2>/dev/null | grep 'iPhone' | grep -v Simulator | grep -v Offline | head -1 | grep -oE '[0-9A-F]{8}-[0-9A-F]{16}' | head -1 || true)
if [[ -z "${UDID}" ]]; then
  UDID=$(xcrun xctrace list devices 2>/dev/null | grep 'iPhone' | grep -v Simulator | head -1 | grep -oE '[0-9A-F]{8}-[0-9A-F]{16}' | head -1 || true)
fi
echo "device=$UDID"
[[ -n "$UDID" ]] || { echo "Connect iPhone with cable and trust this Mac."; exit 1; }

DERIVED="$ROOT/mobile/ios-seal/build"
xcodebuild -project ZezongSeal.xcodeproj -scheme ZezongSeal -configuration Debug \
  -destination "id=${UDID}" -derivedDataPath "$DERIVED" -allowProvisioningUpdates \
  DEVELOPMENT_TEAM=5NPZM4GDHT build

APP="$(find "$DERIVED/Build/Products/Debug-iphoneos" -name 'ContractScanSeal.app' -type d | head -1)"
[[ -n "$APP" ]] || APP="$(find "$DERIVED/Build/Products/Debug-iphoneos" -name '*.app' -type d | head -1)"
[[ -n "$APP" ]] || { echo "Build succeeded but .app not found"; exit 1; }

xcrun devicectl device install app --device "$UDID" "$APP"
echo "Installed ContractScan & eSign & Seal. Unlock phone and open the app."
xcrun devicectl device process launch --device "$UDID" com.zezong.seal 2>/dev/null || echo "If locked, tap the app icon manually."
