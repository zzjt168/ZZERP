#!/usr/bin/env bash
# 安装 AI Center 的 git post-commit hook（可选，不强制）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOOK_DIR="$ROOT/.git/hooks"
mkdir -p "$HOOK_DIR"
HOOK="$HOOK_DIR/post-commit"
cat >"$HOOK" <<'EOF'
#!/usr/bin/env bash
ROOT="$(git rev-parse --show-toplevel)"
# 仅当环境变量开启时跑，避免每次 commit 都刷任务
# 开启： export AI_CENTER_HOOK=1
if [[ "${AI_CENTER_HOOK:-}" != "1" ]]; then
  exit 0
fi
bash "$ROOT/scripts/ai_review.sh"
EOF
chmod +x "$HOOK" "$ROOT/scripts/ai_review.sh" "$ROOT/scripts/ai_center.py"
echo "installed $HOOK"
echo "启用：export AI_CENTER_HOOK=1"
echo "禁用：unset AI_CENTER_HOOK"
