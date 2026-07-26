#!/usr/bin/env bash
# 会员激活后的一键清单（可重复执行，缺什么提示什么）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "========== 泽众盖章 TestFlight 激活后检查 =========="
echo ""
echo "1) 发布证书"
if security find-identity -v -p codesigning | rg -q "Apple Distribution"; then
  echo "   OK 已有 Apple Distribution"
else
  echo "   缺：Xcode → Settings → Accounts → runbangonline → Manage Certificates → + Apple Distribution"
fi

echo ""
echo "2) App Store Connect API Key"
if [[ -f "$ROOT/mobile/ios-seal/signing/asc.env" ]]; then
  # shellcheck disable=SC1091
  source "$ROOT/mobile/ios-seal/signing/asc.env"
fi
if [[ -n "${ASC_KEY_ID:-}" && -n "${ASC_ISSUER_ID:-}" && -f "$HOME/.appstoreconnect/private_keys/AuthKey_${ASC_KEY_ID}.p8" ]]; then
  echo "   OK ASC_KEY_ID=$ASC_KEY_ID"
else
  echo "   缺：ASC → 用户和访问 → 密钥 → 生成 API Key"
  echo "       .p8 → ~/.appstoreconnect/private_keys/AuthKey_<ID>.p8"
  echo "       填写 mobile/ios-seal/signing/asc.env （参考 asc.env.example）"
fi

echo ""
echo "3) 本地资料已就绪"
ls -lh "$ROOT/dist/ios/privacy-zezong-seal.html" "$ROOT/dist/ios/ASC资料草稿.md" 2>/dev/null || true
ls -lh "$ROOT/dist/android/泽众盖章扫描工具.apk" 2>/dev/null || true

echo ""
echo "4) 一键上传（证书+API都 OK 后）"
echo "   bash scripts/upload-seal-testflight.sh"
echo "===================================================="
