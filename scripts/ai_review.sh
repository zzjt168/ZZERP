#!/usr/bin/env bash
# Git post-commit → AI Center 自动送审（可选）
# 安装：bash scripts/install_ai_center_git_hooks.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p tmp/ai-center
DIFF_FILE="tmp/ai-center/last_commit.diff"
git show --stat --patch HEAD >"$DIFF_FILE" 2>/dev/null || git diff HEAD~1 HEAD >"$DIFF_FILE" || true
MSG="$(git log -1 --pretty=%s 2>/dev/null || echo commit)"
export PYTHONPATH=.
python3 scripts/ai_center.py from-git-diff --diff-file "$DIFF_FILE" --title "commit: $MSG" || true
