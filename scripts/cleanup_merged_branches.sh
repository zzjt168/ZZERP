#!/bin/bash
# 清理 ZZERP 仓库中已合并的 cursor/* 分支

set -e

REPO="zzjt168/ZZERP"
BRANCHES=(
  "cursor/actionsheet-more-a370"
  "cursor/ai-loop-human-gate-e0bf"
  "cursor/ai-loop-top-directions-b89a"
  "cursor/apple-hig-touch-17f2"
  "cursor/col-gear-a370"
  "cursor/daily-sync-auto-push-8c3f"
  "cursor/day2-progress-d1fa"
  "cursor/deploy-cn-gz-host-alias-5720"
  "cursor/design-md-po-table-efad"
  "cursor/digital-brain-rules-0138"
  "cursor/erp-speed-c38a"
  "cursor/erp-speed-c38b"
  "cursor/erp-table-hig-tokens-9df1"
  "cursor/fix-zz-origin-https-check-a935"
  "cursor/gjp-batch1-customer-purchase-stock-receipt-5f51"
  "cursor/gjp-batch2-supplier-docs-5f51"
  "cursor/gjp-batch2b-payment-readonly-5f51"
  "cursor/gjp-batch2c-arap-5f51"
  "cursor/gjp-batch3-archives-5f51"
  "cursor/gjp-batch4-finance-goods-5f51"
  "cursor/gjp-batch5-reports-5f51"
  "cursor/gjp-batch6-a-tier-5f51"
  "cursor/gjp-batch7-a-b-tier-5f51"
  "cursor/gjp-batch8-stats-finance-5f51"
  "cursor/gjp-batch9-write-pages-5f51"
  "cursor/gjp-batch10-stocktake-cash-addon-5f51"
  "cursor/gjp-batch11-backend-fixes-5f51"
  "cursor/gjp-batch12-remaining-4899"
  "cursor/gjp-batch13-highrisk-7k3q"
  "cursor/gjp-desktop-table-density-e0cf"
  "cursor/home-hamburger-7c3a"
  "cursor/gjp-mobile-polish-3f8a"
  "cursor/work-chat-4fad"
)

echo "🚀 开始清理已合并的 cursor/* 分支..."
echo "共计 ${#BRANCHES[@]} 个分支"

DELETED=0
FAILED=0

for BRANCH in "${BRANCHES[@]}"; do
  echo "正在删除: $BRANCH"
  
  # 使用 GitHub API 删除分支
  RESPONSE=$(curl -s -X DELETE \
    -H "Authorization: Bearer $GITHUB_TOKEN" \
    -H "Accept: application/vnd.github.v3+json" \
    "https://api.github.com/repos/$REPO/git/refs/heads/$BRANCH")
  
  if echo "$RESPONSE" | grep -q '"ref"'; then
    echo "✅ 成功删除: $BRANCH"
    ((DELETED++))
  else
    echo "❌ 删除失败: $BRANCH"
    echo "   响应: $RESPONSE"
    ((FAILED++))
  fi
done

echo ""
echo "=== 清理完成 ==="
echo "成功删除: $DELETED 个分支"
echo "删除失败: $FAILED 个分支"
