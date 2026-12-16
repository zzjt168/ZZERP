#!/bin/bash
# ZZ Direct 演示脚本
# 用途：演示商家直连系统的各项功能

set -e

echo "=========================================="
echo "ZZ Direct 商家直连系统演示"
echo "=========================================="

# 1. 健康检查
echo ""
echo "1. 健康检查"
echo "------------"
curl -s http://localhost:8765/api/direct/v1/health | jq .

# 2. 创建商家
echo ""
echo "2. 创建商家"
echo "------------"
curl -s -X POST http://localhost:8765/api/direct/v1/merchants \
  -H "Content-Type: application/json" \
  -d '{
    "merchant_name": "演示餐饮店",
    "category": "餐饮",
    "contact_person": "演示员",
    "phone": "13800138000",
    "level": "basic",
    "ai_enabled": true
  }' | jq .

# 3. 查询商家列表
echo ""
echo "3. 查询商家列表"
echo "----------------"
curl -s http://localhost:8765/api/direct/v1/merchants | jq .

# 4. 创建商品
echo ""
echo "4. 创建商品"
echo "-----------"
curl -s -X POST http://localhost:8765/api/direct/v1/products \
  -H "Content-Type: application/json" \
  -d '{
    "merchant_id": 1,
    "product_code": "P001",
    "product_name": "招牌红烧肉",
    "original_price": 5000,
    "stock_qty": 100,
    "ai_generate_desc": true
  }' | jq .

# 5. 查询商品列表
echo ""
echo "5. 查询商品列表"
echo "---------------"
curl -s http://localhost:8765/api/direct/v1/products | jq .

# 6. 创建订单
echo ""
echo "6. 创建订单"
echo "-----------"
curl -s -X POST http://localhost:8765/api/direct/v1/orders \
  -H "Content-Type: application/json" \
  -d '{
    "merchant_id": 1,
    "customer_name": "客户A",
    "customer_phone": "13800138000",
    "items": [
      {
        "product_id": 1,
        "product_name": "招牌红烧肉",
        "quantity": 2,
        "price": 5000
      }
    ],
    "total_amount": 10000,
    "auto_accept": true
  }' | jq .

# 7. 查询订单列表
echo ""
echo "7. 查询订单列表"
echo "---------------"
curl -s http://localhost:8765/api/direct/v1/orders | jq .

# 8. AI生成商品描述
echo ""
echo "8. AI生成商品描述"
echo "-----------------"
curl -s -X POST http://localhost:8765/api/direct/v1/ai/generate-product-desc \
  -G \
  --data-urlencode "product_name=招牌红烧肉" \
  --data-urlencode "category=中餐" \
  --data-urlencode "ingredients=五花肉、酱油、糖" | jq .

# 9. AI营销文案
echo ""
echo "9. AI营销文案"
echo "-------------"
curl -s -X POST http://localhost:8765/api/direct/v1/ai/generate-marketing \
  -G \
  --data-urlencode "merchant_id=1" \
  --data-urlencode "campaign_type=新店开业" \
  --data-urlencode "target_audience=年轻人" | jq .

echo ""
echo "=========================================="
echo "演示完成！"
echo "=========================================="
