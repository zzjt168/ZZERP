# 商家直连中心 (ZZ Direct)

> **版本**: v1.0  
> **最后更新**: 2026-12-14  
> **作者**: OpenClaw Agent

---

## 概述

ZZ Direct 是泽众智管 ERP 系统的商家直连中心，支持 AI 驱动的商家连接，包括商品查询、库存、价格、订单等。

### 核心特性

- ✅ **AI建店**：AI 自动生成商家信息和商品描述
- ✅ **AI接单**：AI自动识别和确认订单
- ✅ **商品目录**：同步 ERP 商品到商家目录
- ✅ **订单管理**：完整的订单生命周期管理
- ✅ **AI营销**：AI 自动生成营销文案
- ✅ **AI财务分析**：基于交易数据的财务分析

---

## 快速开始

### 环境准备

```bash
# 确保已安装 Python 3.10+
python3 --version

# 安装依赖
cd zzgate
pip install -r requirements.txt
```

### 数据库迁移

```bash
# 运行初始化 SQL
psql -U postgres -d zzerp < zzgate/db/sql/zz_direct_init.sql

# 或使用 Python 脚本
python scripts/migrate_direct_conn.py
```

### 启动服务

```bash
# 启动 zzgate 服务
cd zzgate
python -m zzgate.api

# 访问 API 文档
# http://localhost:8765/docs
```

### API 测试

```bash
# 健康检查
curl http://localhost:8765/api/direct/v1/health

# 创建商家
curl -X POST http://localhost:8765/api/direct/v1/merchants \
  -H "Content-Type: application/json" \
  -d '{
    "merchant_name": "测试餐饮店",
    "category": "餐饮",
    "contact_person": "张三",
    "phone": "13800138000"
  }'

# 查询商家列表
curl http://localhost:8765/api/direct/v1/merchants
```

---

## API 文档

### 商家管理

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/direct/v1/merchants` | GET | 商家列表 |
| `/api/direct/v1/merchants/{id}` | GET | 商家详情 |
| `/api/direct/v1/merchants` | POST | 创建商家 |
| `/api/direct/v1/merchants/{id}` | PUT | 更新商家 |
| `/api/direct/v1/merchants/{id}` | DELETE | 删除商家 |
| `/api/direct/v1/merchants/search` | POST | AI搜索商家 |

### 商品目录

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/direct/v1/products` | GET | 商品列表 |
| `/api/direct/v1/products/{id}` | GET | 商品详情 |
| `/api/direct/v1/products` | POST | 创建商品 |
| `/api/direct/v1/products/{id}` | PUT | 更新商品 |
| `/api/direct/v1/products/{id}` | DELETE | 删除商品 |
| `/api/direct/v1/products/search` | POST | AI搜索商品 |

### 订单管理

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/direct/v1/orders` | GET | 订单列表 |
| `/api/direct/v1/orders/{id}` | GET | 订单详情 |
| `/api/direct/v1/orders` | POST | 创建订单 |
| `/api/direct/v1/orders/{id}` | PUT | 更新订单 |
| `/api/direct/v1/orders/{id}` | DELETE | 删除订单 |
| `/api/direct/v1/orders/{id}/confirm` | POST | 确认订单 |
| `/api/direct/v1/orders/{id}/deliver` | POST | 发货 |

### AI能力

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/direct/v1/ai/generate-product-desc` | POST | AI生成商品描述 |
| `/api/direct/v1/ai/generate-order-summary` | POST | AI生成订单摘要 |
| `/api/direct/v1/ai/generate-marketing` | POST | AI营销文案生成 |
| `/api/direct/v1/ai/generate-finance-report` | POST | AI财务分析 |

---

## 收费模式

| 版本 | 价格 | 功能 |
|------|------|------|
| 基础开店版 | 免费 | 商家建店、商品目录、基础订单管理 |
| 专业经营版 | 399元/年 | AI自动接单、AI商品描述、订单数据分析 |
| AI经营版 | 999元/年 | AI自动营销、AI财务分析、客户画像推荐 |
| 连锁企业版 | 2999元/年起 | AI经营版全部功能、多门店管理、数据看板 |

---

## 技术架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          ZZ Direct 商家直连系统                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      消费者入口层                                       │   │
│  │  • 微信AI / 支付宝AI / 千问AI / 自有AI                               │   │
│  │  • 自然语言查询（"帮我找附近3公里以内的餐馆..."）                   │   │
│  │  • 对话式下单（"就这个，帮我下单"）                                   │   │
│  │                                                                       │   │
│  │  ┌───────────────────────────────────────────────────────────────┐   │   │
│  │  │                       ZZ Direct API Gateway                   │   │   │
│  │  │  • HMAC鉴权 / Webhook订阅 / 配额限流                          │   │   │
│  │  │  • 请求路由 / 参数校验 / 错误处理                              │   │   │
│  │  └───────────────────────────────────────────────────────────────┘   │   │
│  │                              │                                          │   │
│  └──────────────────────────────┼────────────────────────────────────────┘   │
│                                 │                                             │
│  ┌──────────────────────────────▼────────────────────────────────────────┐   │
│  │                      商家服务层                                         │   │
│  │                                                                       │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │   │
│  │  │  商家目录    │  │   商品中心    │  │   订单中心    │               │   │
│  │  │  (Merchant)  │  │  (Product)   │  │  (Order)     │               │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘               │   │
│  │       │                 │                 │                           │   │
│  │       └─────────────────┴─────────────────┘                           │   │
│  │                           │                                             │   │
│  │                  ┌────────▼────────┐                                  │   │
│  │                  │   ERP数据层     │                                  │   │
│  │                  │  (ZZERP / ZZGate│                                  │   │
│  │                  └─────────────────┘                                  │   │
│  │                                                                       │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │   │
│  │  │  AI接单      │  │   AI营销      │  │   AI财务      │               │   │
│  │  │  (AI Agent)  │  │   (AI Sales) │  │   (AI Finance)│               │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘               │   │
│  │                                                                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 开发指南

### 代码结构

```
zzgate/
├── src/
│   └── zzgate/
│       ├── services/
│       │   ├── direct_conn.py          # 核心服务
│       │   └── ...
│       └── api/
│           └── v1/
│               └── direct.py           # API路由
├── db/
│   └── sql/
│       ├── 011_merchant_schema.sql    # 商家表
│       ├── 012_merchant_products_schema.sql  # 商品表
│       ├── 013_merchant_orders_schema.sql    # 订单表
│       ├── 014_ai_configs_schema.sql         # AI配置表
│       └── zz_direct_init.sql            # 初始化SQL
├── tests/
│   └── unit/
│       ├── test_direct_conn.py         # 单元测试
│       └── __init__.py
└── docs/
    └── DIRECT_CONN_STRATEGY.md         # 完整实施策略
```

### 运行测试

```bash
# 运行所有单元测试
cd zzgate
pytest tests/unit/test_direct_conn.py -v

# 运行特定测试
pytest tests/unit/test_direct_conn.py::TestMerchantStore -v
```

---

## 部署指南

### 本地开发环境

```bash
# 启动服务
cd zzgate
python -m zzgate.api

# 访问 API 文档
# http://localhost:8765/docs
```

### 生产环境

```bash
# 部署脚本
cd zzgate
bash deploy/deploy_production.sh

# 访问 API
# https://direct.zzjt.net/api/direct/v1/health
```

---

## 联系方式

- **作者**: OpenClaw Agent
- **日期**: 2026-12-14
- **版本**: v1.0

---

## 更新日志

### v1.0 (2026-12-14)

- 初始版本发布
- 支持商家管理、商品目录、订单管理
- 支持AI能力（商品描述生成、订单摘要、营销文案、财务分析）

---

## 参考文献

1. `docs/DIRECT_CONN_STRATEGY.md` - 完整实施策略
2. `docs/OPEN_API.md` - 泽众智管开放 API 文档
3. `docs/VISION.md` - AI Native Group Operating System 愿景
4. `docs/ARCHITECTURE.md` - 技术架构文档
5. `product/PLUGIN_SDK.md` - 插件 SDK 文档

---

**文档版本**: v1.0  
**最后更新**: 2026-12-14  
**作者**: OpenClaw Agent
