# ZZ Direct API 文档

**版本**: v1.0  
**最后更新**: 2026-12-14  
**状态**: 开发中

---

## 概述

ZZ Direct 是泽众智管 ERP 系统的商家直连中心，支持 AI 驱动的商家连接，包括商品查询、库存、价格、订单等。

---

## 认证

所有 API 请求都需要通过 HMAC 鉴权，详见 `docs/OPEN_API.md`。

---

## 商家管理 API

### 1. 商家列表

```http
GET /api/direct/v1/merchants
```

**请求参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tenant_id | string | 否 | 租户ID |
| category | string | 否 | 商家分类 |
| level | string | 否 | 商家等级 |
| status | string | 否 | 商家状态 |
| limit | integer | 否 | 每页数量 (默认20) |
| offset | integer | 否 | 偏移量 (默认0) |

**响应示例**:

```json
{
  "code": 0,
  "msg": "success",
  "request_id": "req-123456",
  "data": {
    "total": 100,
    "limit": 20,
    "offset": 0,
    "data": [
      {
        "id": 1,
        "tenant_id": "tenant-001",
        "merchant_code": "M-1734165600-ABCDEF12",
        "merchant_name": "测试餐饮店",
        "category": "餐饮",
        "level": "basic",
        "status": "active"
      }
    ]
  }
}
```

### 2. 商家详情

```http
GET /api/direct/v1/merchants/{merchant_id}
```

**响应示例**:

```json
{
  "code": 0,
  "msg": "success",
  "request_id": "req-123456",
  "data": {
    "id": 1,
    "tenant_id": "tenant-001",
    "merchant_code": "M-1734165600-ABCDEF12",
    "merchant_name": "测试餐饮店",
    "category": "餐饮",
    "contact_person": "张三",
    "phone": "13800138000",
    "level": "basic",
    "status": "active",
    "ai_enabled": false,
    "auto_accept_orders": true
  }
}
```

### 3. 创建商家

```http
POST /api/direct/v1/merchants
```

**请求体**:

```json
{
  "merchant_name": "测试餐饮店",
  "category": "餐饮",
  "contact_person": "张三",
  "phone": "13800138000",
  "level": "basic",
  "ai_enabled": false,
  "auto_accept_orders": true
}
```

### 4. 更新商家

```http
PUT /api/direct/v1/merchants/{merchant_id}
```

**请求体** (部分更新):

```json
{
  "merchant_name": "更新后的餐饮店",
  "level": "pro"
}
```

### 5. 删除商家

```http
DELETE /api/direct/v1/merchants/{merchant_id}
```

**响应**:

```json
{
  "code": 0,
  "msg": "success",
  "request_id": "req-123456",
  "data": {"deleted": true}
}
```

### 6. AI语义搜索商家

```http
POST /api/direct/v1/merchants/search
```

**请求体**:

```json
{
  "query": "附近3公里的餐馆",
  "category": "餐饮",
  "level": "basic"
}
```

---

## 商品目录 API

### 1. 商品列表

```http
GET /api/direct/v1/products
```

**请求参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tenant_id | string | 否 | 租户ID |
| merchant_id | integer | 否 | 商家ID |
| category | string | 否 | 商品分类 |
| status | string | 否 | 商品状态 |
| is_recommend | boolean | 否 | 是否推荐 |
| limit | integer | 否 | 每页数量 |
| offset | integer | 否 | 偏移量 |

### 2. 商品详情

```http
GET /api/direct/v1/products/{product_id}
```

### 3. 创建商品

```http
POST /api/direct/v1/products
```

**请求体**:

```json
{
  "merchant_id": 1,
  "product_code": "P001",
  "product_name": "招牌菜",
  "original_price": 5000,
  "stock_qty": 100,
  "ai_generate_desc": true
}
```

### 4. 更新商品

```http
PUT /api/direct/v1/products/{product_id}
```

### 5. 删除商品

```http
DELETE /api/direct/v1/products/{product_id}
```

### 6. AI语义搜索商品

```http
POST /api/direct/v1/products/search
```

**请求参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tenant_id | string | 否 | 租户ID |
| merchant_id | integer | 是 | 商家ID |
| query | string | 是 | 搜索关键词 |

---

## 订单管理 API

### 1. 订单列表

```http
GET /api/direct/v1/orders
```

**请求参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tenant_id | string | 否 | 租户ID |
| merchant_id | integer | 否 | 商家ID |
| customer_id | integer | 否 | 客户ID |
| status | string | 否 | 订单状态 |
| order_channel | string | 否 | 订单渠道 |
| limit | integer | 否 | 每页数量 |
| offset | integer | 否 | 偏移量 |

### 2. 订单详情

```http
GET /api/direct/v1/orders/{order_id}
```

### 3. 创建订单

```http
POST /api/direct/v1/orders
```

**请求体**:

```json
{
  "merchant_id": 1,
  "customer_name": "张三",
  "customer_phone": "13800138000",
  "items": [
    {
      "product_id": 1,
      "product_name": "招牌菜",
      "quantity": 2,
      "price": 5000
    }
  ],
  "total_amount": 10000,
  "auto_accept": true
}
```

### 4. 更新订单

```http
PUT /api/direct/v1/orders/{order_id}
```

### 5. 删除订单

```http
DELETE /api/direct/v1/orders/{order_id}
```

### 6. 确认订单

```http
POST /api/direct/v1/orders/{order_id}/confirm
```

**响应**:

```json
{
  "code": 0,
  "msg": "success",
  "request_id": "req-123456",
  "data": {
    "id": 1,
    "status": "confirmed",
    "confirm_at": "2026-12-14T12:00:00Z",
    "confirmed_by": "AI-Agent"
  }
}
```

### 7. 发货

```http
POST /api/direct/v1/orders/{order_id}/deliver
```

**请求体**:

```json
{
  "logistics_company": "顺丰速运",
  "logistics_no": "SF123456789",
  "estimated_delivery_at": "2026-12-15T12:00:00Z"
}
```

---

## AI能力 API

### 1. AI生成商品描述

```http
POST /api/direct/v1/ai/generate-product-desc
```

**请求参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| product_name | string | 是 | 商品名称 |
| category | string | 否 | 商品分类 |
| ingredients | string | 否 | 主要原料 |
| model | string | 否 | AI模型 (默认qwen) |

**响应**:

```json
{
  "code": 0,
  "msg": "success",
  "request_id": "req-123456",
  "data": {
    "description": "【中餐】招牌菜，精选牛肉、辣椒、花椒制作，美味可口，欢迎品尝！"
  }
}
```

### 2. AI生成订单摘要

```http
POST /api/direct/v1/ai/generate-order-summary
```

**请求参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tenant_id | string | 否 | 租户ID |
| order_id | integer | 是 | 订单ID |

### 3. AI营销文案生成

```http
POST /api/direct/v1/ai/generate-marketing
```

**请求参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tenant_id | string | 否 | 租户ID |
| merchant_id | integer | 是 | 商家ID |
| campaign_type | string | 是 | 营销类型 |
| target_audience | string | 否 | 目标人群 |
| platform | string | 否 | 平台 |

### 4. AI财务分析

```http
POST /api/direct/v1/ai/generate-finance-report
```

**请求参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tenant_id | string | 否 | 租户ID |
| merchant_id | integer | 是 | 商家ID |
| date_from | string | 是 | 开始日期 |
| date_to | string | 是 | 结束日期 |
| report_type | string | 是 | 报表类型 |

---

## 错误码

| 错误码 | 说明 |
|--------|------|
| MERCHANT_NOT_FOUND | 商家不存在 |
| MERCHANT_CREATE_ERROR | 创建商家失败 |
| MERCHANT_UPDATE_ERROR | 更新商家失败 |
| MERCHANT_DELETE_ERROR | 删除商家失败 |
| MERCHANT_LIST_ERROR | 商家列表查询失败 |
| MERCHANT_SEARCH_ERROR | 商家搜索失败 |
| PRODUCT_NOT_FOUND | 商品不存在 |
| PRODUCT_CREATE_ERROR | 创建商品失败 |
| PRODUCT_UPDATE_ERROR | 更新商品失败 |
| PRODUCT_DELETE_ERROR | 删除商品失败 |
| PRODUCT_LIST_ERROR | 商品列表查询失败 |
| PRODUCT_SEARCH_ERROR | 商品搜索失败 |
| ORDER_NOT_FOUND | 订单不存在 |
| ORDER_CREATE_ERROR | 创建订单失败 |
| ORDER_UPDATE_ERROR | 更新订单失败 |
| ORDER_DELETE_ERROR | 删除订单失败 |
| ORDER_LIST_ERROR | 订单列表查询失败 |
| ORDER_CONFIRM_ERROR | 确认订单失败 |
| ORDER_DELIVER_ERROR | 发货失败 |
| AI_GENERATE_ERROR | AI生成失败 |
| AI_SUMMARY_ERROR | AI摘要生成失败 |
| AI_MARKETING_ERROR | AI营销生成失败 |
| AI_FINANCE_ERROR | AI财务分析失败 |

---

## 更新日志

### v1.0 (2026-12-14)

- 初始版本发布
- 支持商家管理、商品目录、订单管理
- 支持AI能力（商品描述生成、订单摘要、营销文案、财务分析）

---

**API 文档版本**: v1.0  
**最后更新**: 2026-12-14  
**作者**: OpenClaw Agent
