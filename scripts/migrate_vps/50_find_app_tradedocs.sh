#!/usr/bin/env bash
# 搜 com.zezong.tradedocs / zhiguan 源码位置；
# 找到则打印改 API 为 https://erp.zzjt.net/ 的补丁步骤；找不到打印「源码不可恢复」
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

STATUS=OK
TARGET_API="${TARGET_API:-https://erp.zzjt.net/}"

echo "==> 搜索 tradedocs / zhiguan 源码"
echo "根: ${APP_SCAN_ROOTS[*]}"
echo "目标 API: $TARGET_API"
echo

HITS_FILE="${STATE_DIR}/tradedocs_hits.txt"
: >"$HITS_FILE"
found=0

for root in "${APP_SCAN_ROOTS[@]}"; do
  [[ -d "$root" ]] || continue
  echo "## $root"
  # 包名 / 工程线索
  find "$root" -xdev \( \
      -iname '*tradedocs*' -o -iname '*zhiguan*' -o -iname 'Info.plist' \
      -o -iname 'AndroidManifest.xml' -o -iname 'package.json' \
      -o -iname '*.xcodeproj' -o -iname '*.xcworkspace' -o -iname 'pubspec.yaml' \
    \) 2>/dev/null | head -n 300 | while read -r p; do
    case "$p" in
      */node_modules/*|*/.git/*|*/Pods/*|*/build/*|*/DerivedData/*) continue ;;
    esac
    echo "  PATH $p"
    echo "$p" >>"$HITS_FILE"
  done

  if command -v rg >/dev/null 2>&1; then
    rg -l -i --max-count 1 'com\.zezong\.tradedocs|tradedocs|zhiguan' "$root" \
      -g '!node_modules' -g '!.git' -g '!Pods' -g '!build' 2>/dev/null \
      | head -n 80 | while read -r f; do
      echo "  TEXT $f"
      echo "$f" >>"$HITS_FILE"
    done
  else
    grep -RIl -E 'com\.zezong\.tradedocs|tradedocs|zhiguan' "$root" \
      --exclude-dir=node_modules --exclude-dir=.git --exclude-dir=Pods \
      --exclude-dir=build 2>/dev/null \
      | head -n 80 | while read -r f; do
      echo "  TEXT $f"
      echo "$f" >>"$HITS_FILE"
    done || true
  fi
done

# 去重计数
if [[ -s "$HITS_FILE" ]]; then
  sort -u "$HITS_FILE" -o "$HITS_FILE"
  found="$(wc -l <"$HITS_FILE" | tr -d ' ')"
fi

echo
echo "命中文件/路径数: ${found}"
echo "列表: $HITS_FILE"

if [[ "$found" -eq 0 ]]; then
  echo
  echo "源码不可恢复"
  echo "本机/扫描根下未找到 com.zezong.tradedocs / zhiguan 可改工程。"
  echo "若 App 仅有已签名包：需原工程仓库或备份；无法从商店包可靠回改 API。"
  migrate_result NEED_INPUT "源码不可恢复"
  exit 0
fi

echo
echo "==> 建议补丁步骤（改 API → ${TARGET_API}）"
cat <<EOF
1) 在命中工程里搜旧基址（隧道域/旧 IP/localhost/内网）：
     rg -n 'http://|https://|erp\\.|zzjt|8765|31\\.220|72\\.60|cfargotunnel' <工程根>
2) 将客户端 API Base URL 统一改为：
     ${TARGET_API}
   （注意尾斜杠是否与现有拼接逻辑一致；若代码已带 path，则用 https://erp.zzjt.net 无尾斜杠）
3) iOS：检查 Info.plist ATS、以及 xcconfig / .env / Build Settings 中的 API_HOST。
4) Android：检查 build.gradle productFlavors、res/xml/network_security_config、BuildConfig.API。
5) 改完本地打测试包，确认登录/单据走 https://erp.zzjt.net/（勿再走隧道）。
6) 再提审/内测分发；生产包勿指向旧机 ${OLD_IP}。
EOF

# 尝试打印几处可能的 URL 字面量
echo
echo "==> 样例命中（最多 20 行）"
if command -v rg >/dev/null 2>&1; then
  head -n 40 "$HITS_FILE" | while read -r f; do
    [[ -f "$f" ]] || continue
    rg -n -i 'https?://[^\"'\'' ]+|api[_-]?base|base[_-]?url|erp\.zzjt' "$f" 2>/dev/null | head -n 3 \
      | sed "s|^|$f:|" || true
  done | head -n 20
else
  head -n 20 "$HITS_FILE"
fi

migrate_result "$STATUS"
