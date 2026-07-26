#!/usr/bin/env bash
# 收集员工 iPhone UDID 的说明页（可本地打开，也可放到内网）
# 用法：open scripts/udid-guide.html
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
open "$ROOT/scripts/udid-guide.html" 2>/dev/null || true
echo "已打开 UDID 获取说明。让销售按页上步骤把设备号发到微信即可。"
