#!/usr/bin/env bash
# 开通 / 上传 TestFlight 构建（需已付费苹果开发者 + App Store Connect 权限）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"
cd "$ROOT/mobile/ios-seal"

DIST="$ROOT/dist/ios-testflight"
API_KEY_DIR="${ASC_API_KEY_DIR:-$HOME/.appstoreconnect/private_keys}"
mkdir -p "$DIST" "$API_KEY_DIR"

echo "=== 检查发布证书 ==="
if ! security find-identity -v -p codesigning | rg -q "Apple Distribution"; then
  echo "缺少 Apple Distribution 证书。"
  echo "原因常见：苹果账号是免费开发者，或未在 developer.apple.com 创建发布证书。"
  echo "付费开通后，在 Xcode → Settings → Accounts → Manage Certificates → + Apple Distribution"
  exit 2
fi

echo "=== 检查 App Store Connect API Key ==="
# 期望：AuthKey_XXXXXX.p8 + 环境变量 ASC_KEY_ID ASC_ISSUER_ID
if [[ -z "${ASC_KEY_ID:-}" || -z "${ASC_ISSUER_ID:-}" ]]; then
  if [[ -f "$ROOT/mobile/ios-seal/signing/asc.env" ]]; then
    # shellcheck disable=SC1091
    source "$ROOT/mobile/ios-seal/signing/asc.env"
  fi
fi
if [[ -z "${ASC_KEY_ID:-}" || -z "${ASC_ISSUER_ID:-}" ]]; then
  echo "未配置 ASC_KEY_ID / ASC_ISSUER_ID。"
  echo "请到 App Store Connect → 用户和访问 → 密钥 → App Store Connect API 新建密钥，"
  echo "把 .p8 放到 $API_KEY_DIR/AuthKey_<KEY_ID>.p8"
  echo "并在 mobile/ios-seal/signing/asc.env 写入："
  echo "  export ASC_KEY_ID=..."
  echo "  export ASC_ISSUER_ID=..."
  exit 3
fi

KEY_FILE="$API_KEY_DIR/AuthKey_${ASC_KEY_ID}.p8"
[[ -f "$KEY_FILE" ]] || { echo "找不到 $KEY_FILE"; exit 3; }

xcodegen generate
rm -rf "$DIST/ZezongSeal.xcarchive" "$DIST/export"
mkdir -p "$DIST/export"

echo "=== 归档 ==="
xcodebuild -project ZezongSeal.xcodeproj -scheme ZezongSeal \
  -configuration Release -destination 'generic/platform=iOS' \
  -archivePath "$DIST/ZezongSeal.xcarchive" \
  DEVELOPMENT_TEAM=5NPZM4GDHT CODE_SIGN_STYLE=Automatic \
  -allowProvisioningUpdates archive

echo "=== 导出 App Store IPA ==="
xcodebuild -exportArchive \
  -archivePath "$DIST/ZezongSeal.xcarchive" \
  -exportPath "$DIST/export" \
  -exportOptionsPlist ExportOptions-appstore.plist \
  -allowProvisioningUpdates

IPA=$(find "$DIST/export" -name '*.ipa' | head -1)
[[ -n "$IPA" ]] || { echo "未导出 IPA"; exit 4; }
cp "$IPA" "$DIST/泽众盖章扫描工具-TestFlight.ipa"

echo "=== 上传到 App Store Connect ==="
xcrun altool --upload-app --type ios -f "$IPA" \
  --apiKey "$ASC_KEY_ID" --apiIssuer "$ASC_ISSUER_ID"

cat > "$DIST/下一步-TestFlight邀请.txt" <<'EOF'
上传成功后（处理约 5–20 分钟）：
1. 打开 https://appstoreconnect.apple.com → 我的 App → 泽众盖章扫描工具 → TestFlight
2. 内部测试：把销售加为团队用户后加入测试组；或
3. 外部测试：创建组 → 添加构建 → 用邮箱/公开链接邀请
4. 员工手机安装「TestFlight」→ 打开邀请 → 安装 → 登录 admin / zz123456
EOF

echo "完成。IPA=$DIST/泽众盖章扫描工具-TestFlight.ipa"
echo "请按 $DIST/下一步-TestFlight邀请.txt 发邀请。"
