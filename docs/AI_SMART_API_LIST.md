# AI智管 API 列表

> **创建日期**: 2026-12-17  
> **项目**: ZZERP AI 智管  
> **版本**: v1.0

---

## 📋 API 概览

| 分类 | 接口 | 方法 | 路径 | 描述 |
|------|------|------|------|------|
| 📊 经营数据 | GET | `/api/ai/metrics` | 获取经营数据总览 |
| 📊 经营数据 | GET | `/api/ai/dormant-customers` | 获取沉睡客户列表 |
| 📊 经营数据 | GET | `/api/ai/top-sellers` | 获取销售业绩 TOP10 |
| 💡 AI洞察 | GET | `/api/ai/insights` | 获取经营洞察 |
| 🔔 客户激活 | POST | `/api/ai/activate/:customerId` | 激活单个客户 |
| 🔔 客户激活 | POST | `/api/ai/activate-all` | 批量激活客户 |
| 📈 AI预测 | GET | `/api/ai/customer/:id/analysis` | 分析客户行为 |
| 💬 AI消息 | POST | `/api/ai/message/generate` | 生成客户激活话术 |
| 📈 AI预测 | GET | `/api/ai/sales-predict` | 获取销售预测 |
| 📈 AI预测 | GET | `/api/ai/segmentation` | 客户分群分析 |

---

## 📊 经营数据 API

### 1. 获取经营数据总览

**接口**: `GET /api/ai/metrics`

**描述**: 获取经营数据总览，包括活跃客户数、沉睡客户数、订单数、利润等指标。

**请求示例**:
```bash
curl -X GET http://localhost:8765/api/ai/metrics \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**响应示例**:
```json
{
  "ok": true,
  "metrics": {
    "activeCustomers": 150,
    "dormantCustomers": 35,
    "totalCustomers": 1280,
    "totalOrders": 5678,
    "todayNewCustomers": 5,
    "todayNewOrders": 12,
    "thisMonthProfit": 123456.78,
    "aiProfit": 0,
    "status": "connected"
  }
}
```

---

### 2. 获取沉睡客户列表

**接口**: `GET /api/ai/dormant-customers`

**描述**: 获取 55 天以上未下单的沉睡客户列表，支持分页。

**请求参数**:
| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| page | number | 否 | 1 | 页码 |
| pageSize | number | 否 | 20 | 每页数量 |

**请求示例**:
```bash
curl -X GET "http://localhost:8765/api/ai/dormant-customers?page=1&pageSize=20" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**响应示例**:
```json
{
  "ok": true,
  "customers": [
    {
      "name": "张三公司",
      "lastOrder": "2026-10-15",
      "profit": -5000,
      "overdue_days": 63
    }
  ],
  "total": 35,
  "page": 1,
  "pageSize": 20
}
```

---

### 3. 获取销售业绩 TOP10

**接口**: `GET /api/ai/top-sellers`

**描述**: 获取销售业绩排名前 10 的销售员列表。

**请求参数**:
| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| limit | number | 否 | 10 | 返回数量 |
| period | string | 否 | month | 时间周期（month/quarter/year） |

**请求示例**:
```bash
curl -X GET "http://localhost:8765/api/ai/top-sellers?limit=10&period=month" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**响应示例**:
```json
{
  "ok": true,
  "sellers": [
    {
      "name": "李四",
      "orderCount": 45,
      "qty": 1200,
      "amount": 234567.89,
      "costAmount": 180000,
      "profit": 54567.89
    }
  ],
  "total": 50,
  "period": "month"
}
```

---

## 💡 AI洞察 API

### 4. 获取经营洞察

**接口**: `GET /api/ai/insights`

**描述**: 获取经营洞察，包括利润、沉睡客户提醒、活跃客户等分析。

**请求参数**:
| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| period | string | 否 | month | 时间周期 |

**请求示例**:
```bash
curl -X GET "http://localhost:8765/api/ai/insights?period=month" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**响应示例**:
```json
{
  "ok": true,
  "period": "month",
  "metrics": {
    "activeCustomers": 150,
    "dormantCustomers": 35,
    "thisMonthProfit": 123456.78
  },
  "insights": [
    {
      "type": "profit",
      "title": "本月利润",
      "value": "¥123,456.78",
      "description": "本月已确认销售订单的总利润"
    },
    {
      "type": "dormant",
      "title": "沉睡客户提醒",
      "value": "35 位",
      "description": "55天以上未下单的客户",
      "action": "立即激活"
    }
  ],
  "generatedAt": "2026-12-17T08:48:12.000Z"
}
```

---

## 🔔 客户激活 API

### 5. 激活单个客户

**接口**: `POST /api/ai/activate/:customerId`

**描述**: 激活单个沉睡客户，发送激活消息。

**路径参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| customerId | string | 是 | 客户 ID |

**请求体**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| message | string | 是 | 激活消息内容 |
| customerName | string | 否 | 客户名称 |

**请求示例**:
```bash
curl -X POST http://localhost:8765/api/ai/activate/123 \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "欢迎回来！我们为您准备了专属优惠券...",
    "customerName": "张三公司"
  }'
```

**响应示例**:
```json
{
  "ok": true,
  "status": "pending",
  "customerId": "123",
  "customerName": "张三公司",
  "messageLength": 28,
  "sentAt": "2026-12-17T08:48:12.000Z"
}
```

**权限要求**:
- 需要登录用户
- 消息内容不能为空

---

### 6. 批量激活客户

**接口**: `POST /api/ai/activate-all`

**描述**: 批量激活多个沉睡客户，发送激活消息。

**请求体**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| message | string | 是 | 激活消息内容 |
| customerIds | array | 是 | 客户 ID 数组 |

**请求示例**:
```bash
curl -X POST http://localhost:8765/api/ai/activate-all \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "欢迎回来！我们为您准备了专属优惠券...",
    "customerIds": ["123", "456", "789"]
  }'
```

**响应示例**:
```json
{
  "ok": true,
  "status": "pending",
  "messageLength": 28,
  "customerCount": 3,
  "sentAt": "2026-12-17T08:48:12.000Z"
}
```

**权限要求**:
- 需要登录用户
- 需要 `activate_customers` 权限
- 消息内容不能为空
- 至少选择一个客户

---

## 📈 AI预测 API

### 7. 分析客户行为

**接口**: `GET /api/ai/customer/:customerId/analysis`

**描述**: 分析指定客户的购买行为和偏好。

**路径参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| customerId | string | 是 | 客户 ID |

**请求示例**:
```bash
curl -X GET http://localhost:8765/api/ai/customer/123/analysis \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**响应示例**:
```json
{
  "ok": true,
  "analysis": {
    "totalOrders": 25,
    "totalAmount": 123456.78,
    "avgOrderAmount": 4938.27,
    "lastOrderDate": "2026-10-15",
    "favoriteProducts": ["产品A", "产品B"],
    "preferredChannel": "微信"
  }
}
```

---

### 8. 生成客户激活话术

**接口**: `POST /api/ai/message/generate`

**描述**: 根据客户信息生成个性化的激活话术。

**请求体**:
| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| customerId | string | 是 | - | 客户 ID |
| channel | string | 否 | wechat | 消息渠道（wechat/sms/email） |
| purpose | string | 否 | activate | 消息目的（activate/recover/reminder） |

**请求示例**:
```bash
curl -X POST http://localhost:8765/api/ai/message/generate \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "customerId": "123",
    "channel": "wechat",
    "purpose": "activate"
  }'
```

**响应示例**:
```json
{
  "ok": true,
  "message": "欢迎回来！张三公司，我们为您准备了专属优惠券，期待您的再次光临！",
  "channel": "wechat",
  "purpose": "activate"
}
```

---

### 9. 获取销售预测

**接口**: `GET /api/ai/sales-predict`

**描述**: 预测未来一段时间的销售趋势。

**请求示例**:
```bash
curl -X GET http://localhost:8765/api/ai/sales-predict \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**响应示例**:
```json
{
  "ok": true,
  "prediction": {
    "nextWeek": 50000,
    "nextMonth": 200000,
    "nextQuarter": 600000,
    "confidence": 0.85
  }
}
```

---

### 10. 客户分群分析

**接口**: `GET /api/ai/segmentation`

**描述**: 对客户进行分群分析， identify 不同类型的客户群体。

**请求示例**:
```bash
curl -X GET http://localhost:8765/api/ai/segmentation \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**响应示例**:
```json
{
  "ok": true,
  "segments": [
    {
      "name": "高价值客户",
      "count": 50,
      "avgOrderAmount": 10000,
      "loyalty": "high"
    },
    {
      "name": "潜力客户",
      "count": 200,
      "avgOrderAmount": 2000,
      "loyalty": "medium"
    },
    {
      "name": "沉睡客户",
      "count": 35,
      "avgOrderAmount": 500,
      "loyalty": "low"
    }
  ]
}
```

---

## 📊 API 调用链

```
前端页面 (AiCustomerHome.vue)
  ↓
API 客户端 (web/src/api/aiSmart.js)
  ↓
API 路由 (web/src/server/routes/aiSmart.js)
  ↓
ERP API (http://127.0.0.1:8765/api/erp/*)
  ↓
后端分析 (erp_api.py)
```

---

## 🔐 安全特性

| 特性 | 说明 |
|------|------|
| ✅ 权限验证 | 所有接口需要登录用户 |
| ✅ 输入校验 | 消息内容不能为空 |
| ✅ 批量激活权限 | 需要 `activate_customers` 权限 |
| ✅ 错误处理 | 详细的错误信息返回 |
| ✅ 数据来源 | 复用真实 ERP API |

---

## 📂 相关文件

| 文件 | 说明 |
|------|------|
| `web/src/api/aiSmart.js` | AI智管 API 客户端 |
| `web/src/server/routes/aiSmart.js` | AI智管 API 路由 |
| `web/src/views/AiCustomerHome.vue` | AI客户宝页面 |
| `web/src/views/AiSmartCenter.vue` | AI智管中心页面 |

---

**文档版本**: v1.0  
**更新日期**: 2026-12-17  
**状态**: ✅ 已完成
