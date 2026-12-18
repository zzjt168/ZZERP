#!/usr/bin/env bash
# 兼容入口 — 委托独立守护 `python3 -m zzharness watchdog --once`。
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
exec python3 -m zzharness watchdog --once
