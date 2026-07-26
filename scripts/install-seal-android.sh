#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_DIR="$ROOT/mobile/harmony-seal"
DIST="$ROOT/dist/android"
SEALS_SRC="$ROOT/zezong/static/seals"
ASSETS="$APP_DIR/app/src/main/assets/seals"

# Android 构建需 JDK 17（勿用 JDK 21+）
export JAVA_HOME="${JAVA_HOME:-/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home}"
export PATH="$JAVA_HOME/bin:$PATH"

mkdir -p "$ASSETS" "$DIST"
cp "$SEALS_SRC"/*.png "$ASSETS/"
cp "$SEALS_SRC/manifest.json" "$ASSETS/" 2>/dev/null || true
if [[ -f "$ROOT/brand/logo/apply_company_logo.py" ]]; then
  python3 "$ROOT/brand/logo/apply_company_logo.py" >/dev/null 2>&1 || true
fi

cd "$APP_DIR"
echo "sdk.dir=/opt/homebrew/share/android-commandlinetools" > local.properties
if [[ -x ./gradlew ]]; then
  ./gradlew :app:assembleDebug --quiet || gradle :app:assembleDebug --no-daemon --quiet
else
  gradle :app:assembleDebug --no-daemon --quiet
fi

APK="$APP_DIR/app/build/outputs/apk/debug/app-debug.apk"
OUT="$DIST/泽众盖章扫描工具.apk"
cp "$APK" "$OUT"
echo "APK=$OUT"
ls -lh "$OUT"

if command -v adb >/dev/null; then
  DEV=$(adb devices | awk 'NR>1 && $2=="device"{print $1; exit}')
  if [[ -n "${DEV:-}" ]]; then
    echo "install -> $DEV"
    adb -s "$DEV" install -r "$OUT"
    adb -s "$DEV" shell monkey -p com.zezong.seal -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1 || true
    echo "已装到手机。桌面打开「泽众盖章扫描工具」即可（拍照→拖章→确认盖章）。"
  else
    echo "未检测到手机。把安装包发给销售： $OUT"
    echo "手机需允许「安装未知应用」。"
  fi
fi
