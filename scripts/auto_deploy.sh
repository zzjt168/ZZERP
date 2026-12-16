#!/usr/bin/env bash
# 自动部署脚本：执行git commit后自动上映到国内VPS
# 用法：bash scripts/auto_deploy.sh "commit message"

set -euo pipefail

# 检查是否有更改需要提交
if ! git diff-index --quiet HEAD --; then
    echo "发现更改，正在提交..."
    git add -A
    git commit -m "${1:-自动提交}"
fi

# 推送到远程仓库
echo "正在推送到远程仓库..."
git push origin main

# 执行双端上映
echo "正在部署到国内VPS..."
bash scripts/deploy_zzerp_dual.sh

echo "部署完成！"
