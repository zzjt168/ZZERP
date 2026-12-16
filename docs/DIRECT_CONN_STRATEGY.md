# ZZ Direct 商家直连系统 - 实施策略文档

> **文档版本**: v1.0  
> **创建日期**: 2026-12-14  
> **作者**: OpenClaw Agent  
> **关联文档**: `AGENTS.md`, `HANDOVER.md`, `PROGRESS.md`, `ARCHITECTURE.md`, `VISION.md`

---

## 1. 商业价值定位

### 1.1 战略定位

根据老板的商业逻辑分析，商家直连系统（ZZ Direct）是：

- **不是**：传统外卖APP、平台型电商
- **而是**：AI时代的商家连接器 - 让AI负责寻找客户，让商家直接完成交易，我们负责提供连接双方的商业基础设施

### 1.2 核心价值主张

```
过去：人找商品 → 人搜索店铺 → 人比较价格 → 人操作多个APP
未来：AI帮人找商品 → AI筛选商家 → AI自动比较价格 → 一句话完成交易

我们的角色：AI巨头（微信/支付宝/千问）与中小商家之间的连接器
收入来源：软件服务费 + 订单服务费
```

### 1.3 市场机会

| 市场 | 机会点 | 收费模式 | 预估潜力 |
|------|--------|----------|----------|
| 工业品采购 | AI工厂采购直连 | 年费+服务费 | ★★★★★ |
| 商家直连 | AI商家直连系统 | 商家年费+订单费 | ★★★★★ |
| 本地生活 | AI本地生活服务 | 商家年费+订单费 | ★★★★☆ |
| 餐饮外卖 | AI餐饮自营外卖 | 年费+订单费 | ★★★★☆ |

---

## 2. 技术架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          ZZ Direct 商家直连系统                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      消费者入口层                                       │   │
│  │  • 微信AI / 支付宝AI / 千问AI / 自有AI                               │   │
│  │  • 自然语言查询（"帮我找附近3公里以内的餐馆..."）                     │   │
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
│  │  │  (AI Agent)  │  │   (AI Sales) │  │   (AI Finance)│               │
│  │  └──────────────┘  └──────────────┘  └──────────────┘               │   │
│  │                                                                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 数据模型设计

#### 商家表 (merchants)

```python
# zzgate/db/sql/011_merchant_schema.sql
CREATE TABLE merchants (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    merchant_code VARCHAR(50) UNIQUE NOT NULL,  # 商家编码
    merchant_name VARCHAR(200) NOT NULL,        # 商家名称
    category VARCHAR(100),                       # 商家分类（餐饮/零售/服务等）
    contact_person VARCHAR(100),                 # 联系人
    phone VARCHAR(20),                           # 联系电话
    email VARCHAR(100),                          # 邮箱
    address TEXT,                                # 详细地址
    longitude DECIMAL(10, 6),                    # 经度
    latitude DECIMAL(10, 6),                     # 纬度
    distance_to_center DECIMAL(8, 2),            # 距离中心距离（公里）
    
    # 商家等级
    level VARCHAR(20) DEFAULT 'basic',           # basic/pro/enterprise
    status VARCHAR(20) DEFAULT 'active',         # active/suspended/inactive
    
    # AI能力
    ai_enabled BOOLEAN DEFAULT false,             # 是否启用AI能力
    ai_model VARCHAR(50) DEFAULT 'qwen',         # AI模型选择
    auto_accept_orders BOOLEAN DEFAULT true,     # 自动接单
    auto_reply_enabled BOOLEAN DEFAULT false,    # 自动回复
    payment_methods JSONB DEFAULT '[]',          # 支付方式
    
    # 账号信息
    wechat_mp_id VARCHAR(100),                   # 微信公众号
    alipay_app_id VARCHAR(100),                  # 支付宝应用ID
    qianwen_api_key VARCHAR(200),                # 千问API密钥
    ai_config JSONB DEFAULT '{}',                # AI配置（prompt、参数等）
    
    # 订阅信息
    subscription_plan VARCHAR(50),               # 订阅计划
    subscription_starts_at TIMESTAMPTZ,
    subscription_ends_at TIMESTAMPTZ,
    monthly_fee INTEGER DEFAULT 0,               # 月费（分）
    per_order_fee INTEGER DEFAULT 0,             # 单笔订单服务费（分）
    
    # 统计信息
    total_orders INTEGER DEFAULT 0,
    total_revenue INTEGER DEFAULT 0,
    active_days INTEGER DEFAULT 0,
    last_order_at TIMESTAMPTZ,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

CREATE INDEX idx_merchants_tenant ON merchants(tenant_id);
CREATE INDEX idx_merchants_code ON merchants(merchant_code);
CREATE INDEX idx_merchants_category ON merchants(category);
CREATE INDEX idx_merchants_location ON merchants longitude, latitude);
CREATE INDEX idx_merchants_status ON merchants(status);
CREATE INDEX idx_merchants_level ON merchants(level);
CREATE INDEX idx_merchants_subscription ON merchants(subscription_plan, subscription_ends_at);
```

#### 商品目录表 (merchant_products)

```python
# zzgate/db/sql/012_merchant_products_schema.sql
CREATE TABLE merchant_products (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id),
    product_code VARCHAR(100) NOT NULL,          # 商品编码
    product_name VARCHAR(200) NOT NULL,          # 商品名称
    category_id BIGINT,                          # 商品分类ID（关联商品中心）
    category_path VARCHAR(500),                  # 商品分类路径
    
    # 商品信息
    description TEXT,                            # 商品描述
    short_description VARCHAR(500),              # 短描述
    main_image_url VARCHAR(500),                 # 主图URL
    images JSONB DEFAULT '[]',                   # 多图
    unit VARCHAR(20) DEFAULT '件',               # 单位
    
    # 价格信息
    original_price INTEGER NOT NULL,             # 原价（分）
    discounted_price INTEGER,                    # 折后价（分）
    min_order_qty INTEGER DEFAULT 1,             # 最小起订量
    stock_qty INTEGER DEFAULT 0,                 # 库存数量
    safety_stock INTEGER DEFAULT 10,             # 安全库存
    
    # 服务信息
    has_delivery BOOLEAN DEFAULT true,           # 是否支持配送
    delivery_fee INTEGER DEFAULT 0,              # 配送费（分）
    delivery_time VARCHAR(50),                   # 配送时间（如"30分钟送达"）
    has_pickup BOOLEAN DEFAULT false,            # 是否支持自提
    pickup_location VARCHAR(200),                # 自提点
    
    # 排序与展示
    display_order INTEGER DEFAULT 0,             # 显示顺序
    is_popular BOOLEAN DEFAULT false,            # 是否热门
    is_recommend BOOLEAN DEFAULT false,          # 是否推荐
    is_new BOOLEAN DEFAULT false,                # 是否新品
    
    # 状态
    status VARCHAR(20) DEFAULT 'active',         # active/suspended/discontinued
    approved BOOLEAN DEFAULT false,              # 是否审核通过
    
    # AI信息
    ai_generated_desc TEXT,                      # AI生成描述
    ai_recommend_tags JSONB DEFAULT '[]',        # AI推荐标签
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    
    UNIQUE(tenant_id, merchant_id, product_code)
);

CREATE INDEX idx_merchant_products_tenant ON merchant_products(tenant_id);
CREATE INDEX idx_merchant_products_merchant ON merchant_products(merchant_id);
CREATE INDEX idx_merchant_products_category ON merchant_products(category_id);
CREATE INDEX idx_merchant_products_status ON merchant_products(status);
CREATE INDEX idx_merchant_products_popular ON merchant_products(is_popular);
CREATE INDEX idx_merchant_products_recommend ON merchant_products(is_recommend);
CREATE INDEX idx_merchant_products_stock ON merchant_products(stock_qty);
CREATE INDEX idx_merchant_products_location ON merchant_products USING gist (point(longitude, latitude));
```

#### 订单表 (merchant_orders)

```python
# zzgate/db/sql/013_merchant_orders_schema.sql
CREATE TABLE merchant_orders (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    order_no VARCHAR(50) UNIQUE NOT NULL,        # 订单编号
    merchant_id BIGINT NOT NULL REFERENCES merchants(id),
    customer_id BIGINT,                          # 客户ID（可为空，匿名订单）
    
    # 订单基本信息
    order_type VARCHAR(20) DEFAULT 'online',     # online/offline/phone
    order_channel VARCHAR(50) DEFAULT 'wechat',  # wechat/alipay/qianwen/custom
    order_source VARCHAR(100),                   # 订单来源（如"微信小程序-美团"）
    
    # 客户信息
    customer_name VARCHAR(100),                  # 客户姓名
    customer_phone VARCHAR(20),                  # 客户电话
    customer_address TEXT,                       # 收货地址
    customer_note TEXT,                          # 客户备注
    
    # 商品明细
    items JSONB NOT NULL,                        # 商品明细[{product_id, product_name, quantity, price, ...}]
    items_count INTEGER DEFAULT 0,               # 商品总数
    items_total INTEGER NOT NULL,                # 商品小计（分）
    
    # 价格信息
    subtotal INTEGER NOT NULL,                   # 小计（分）
    discount_amount INTEGER DEFAULT 0,           # 优惠金额（分）
    delivery_fee INTEGER DEFAULT 0,              # 配送费（分）
    tax_amount INTEGER DEFAULT 0,                # 税额（分）
    total_amount INTEGER NOT NULL,               # 订单总金额（分）
    
    # 支付信息
    payment_method VARCHAR(50),                  # 支付方式
    payment_status VARCHAR(20) DEFAULT 'pending',# pending/paid/refunded
    paid_amount INTEGER DEFAULT 0,               # 已付金额（分）
    paid_at TIMESTAMPTZ,                         # 支付时间
    
    # 订单状态
    status VARCHAR(20) DEFAULT 'pending',        # pending/confirmed/delivering/delivered/completed/cancelled
    confirm_at TIMESTAMPTZ,                      # 确认时间
    deliver_at TIMESTAMPTZ,                      # 发货时间
    delivered_at TIMESTAMPTZ,                    # 完成时间
    cancel_at TIMESTAMPTZ,                       # 取消时间
    cancel_reason TEXT,                          # 取消原因
    
    # 物流信息
    logistics_company VARCHAR(100),              # 物流公司
    logistics_no VARCHAR(100),                   # 物流单号
    estimated_delivery_at TIMESTAMPTZ,           # 预计送达时间
    
    # AI信息
    ai_order_summary TEXT,                       # AI生成订单摘要
    ai_recommend_products JSONB DEFAULT '[]',    # AI推荐商品
    ai_discount_eligible BOOLEAN DEFAULT false,  # AI优惠资格
    ai_discount_amount INTEGER DEFAULT 0,        # AI优惠金额
    
    # 审计信息
    created_by VARCHAR(100),                     # 创建人
    confirmed_by VARCHAR(100),                   # 确认人
    completed_by VARCHAR(100),                   # 完成人
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

CREATE INDEX idx_merchant_orders_tenant ON merchant_orders(tenant_id);
CREATE INDEX idx_merchant_orders_no ON merchant_orders(order_no);
CREATE INDEX idx_merchant_orders_merchant ON merchant_orders(merchant_id);
CREATE INDEX idx_merchant_orders_customer ON merchant_orders(customer_id);
CREATE INDEX idx_merchant_orders_channel ON merchant_orders(order_channel);
CREATE INDEX idx_merchant_orders_status ON merchant_orders(status);
CREATE INDEX idx_merchant_orders_payment ON merchant_orders(payment_status);
CREATE INDEX idx_merchant_orders_date ON merchant_orders(created_at DESC);
CREATE INDEX idx_merchant_orders_amount ON merchant_orders(total_amount);
```

#### AI配置表 (ai_configs)

```python
# zzgate/db/sql/014_ai_configs_schema.sql
CREATE TABLE ai_configs (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id),
    config_type VARCHAR(50) NOT NULL,            # prompt/product_desc/order_summary等
    config_name VARCHAR(100) NOT NULL,           # 配置名称
    config_content JSONB NOT NULL,               # 配置内容
    is_default BOOLEAN DEFAULT false,            # 是否默认配置
    usage_count INTEGER DEFAULT 0,               # 使用次数
    last_used_at TIMESTAMPTZ,                    # 最后使用时间
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    UNIQUE(tenant_id, merchant_id, config_type, config_name)
);

CREATE INDEX idx_ai_configs_tenant ON ai_configs(tenant_id);
CREATE INDEX idx_ai_configs_merchant ON ai_configs(merchant_id);
CREATE INDEX idx_ai_configs_type ON ai_configs(config_type);
```

### 2.3 API 设计

#### 商家管理 API

```
# 商家列表（支持AI筛选）
GET /api/direct/v1/merchants
{
  "query": "附近3公里的餐馆",  # AI自然语言查询
  "category": "餐饮",          # 分类筛选
  "level": "pro",             # 商家等级
  "limit": 20,
  "offset": 0
}

# 商家详情
GET /api/direct/v1/merchants/{merchant_id}

# 创建商家（AI建店）
POST /api/direct/v1/merchants
{
  "merchant_name": "XX餐饮店",
  "category": "餐饮",
  "contact_person": "张三",
  "phone": "13800138000",
  "address": "北京市朝阳区XX路XX号",
  "longitude": 116.404,
  "latitude": 39.915,
  "level": "basic",
  "ai_enabled": true,
  "auto_accept_orders": true
}

# 更新商家
PUT /api/direct/v1/merchants/{merchant_id}

# 删除商家（软删）
DELETE /api/direct/v1/merchants/{merchant_id}
```

#### 商品目录 API

```
# 商品列表（支持AI推荐）
GET /api/direct/v1/products
{
  "merchant_id": 123,
  "category": "热门菜品",
  "is_recommend": true,
  "query": "推荐今天热销菜品",
  "limit": 20,
  "offset": 0
}

# 商品详情
GET /api/direct/v1/products/{product_id}

# 创建商品（AI生成商品描述）
POST /api/direct/v1/products
{
  "merchant_id": 123,
  "product_code": "P001",
  "product_name": "XX招牌菜",
  "description": "AI自动生成描述...",  # 可选，AI自动填充
  "original_price": 5000,             # 50元
  "stock_qty": 100,
  "is_recommend": true
}

# 更新商品
PUT /api/direct/v1/products/{product_id}

# 商品搜索（AI语义搜索）
POST /api/direct/v1/products/search
{
  "query": "辣的牛肉菜",
  "merchant_id": 123
}
```

#### 订单管理 API

```
# 订单列表（支持AI筛选）
GET /api/direct/v1/orders
{
  "merchant_id": 123,
  "status": "pending",
  "channel": "wechat",
  "date_from": "2026-12-14",
  "date_to": "2026-12-14",
  "limit": 20,
  "offset": 0
}

# 订单详情
GET /api/direct/v1/orders/{order_id}

# 创建订单（AI自动下单）
POST /api/direct/v1/orders
{
  "merchant_id": 123,
  "customer_name": "张三",
  "customer_phone": "13800138000",
  "customer_address": "北京市朝阳区XX路XX号",
  "items": [
    {"product_id": 456, "product_name": "XX招牌菜", "quantity": 2, "price": 5000}
  ],
  "order_channel": "wechat",
  "ai_enabled": true
}

# 确认订单（AI自动接单）
POST /api/direct/v1/orders/{order_id}/confirm
{
  "confirmed_by": "AI-Agent",
  "ai_order_summary": "客户张三订购XX招牌菜2份，总金额100元..."
}

# 发货
POST /api/direct/v1/orders/{order_id}/deliver
{
  "logistics_company": "顺丰速运",
  "logistics_no": "SF123456789",
  "estimated_delivery_at": "2026-12-15T12:00:00Z"
}
```

#### AI能力 API

```
# AI生成商品描述
POST /api/direct/v1/ai/generate-product-desc
{
  "product_name": "XX招牌菜",
  "product_category": "中餐",
  "ingredients": "牛肉、辣椒、花椒",
  "cooking_method": "爆炒"
}

# AI生成订单摘要
POST /api/direct/v1/ai/generate-order-summary
{
  "order_id": 789,
  "items": [...],
  "customer_info": {...}
}

# AI营销（生成宣传文案）
POST /api/direct/v1/ai/generate-marketing
{
  "merchant_id": 123,
  "campaign_type": "new-year-promotion",
  "target_audience": "年轻人",
  "platform": "wechat"
}

# AI财务分析
POST /api/direct/v1/ai/generate-finance-report
{
  "merchant_id": 123,
  "date_from": "2026-12-01",
  "date_to": "2026-12-14",
  "report_type": "daily-sales"
}
```

---

## 3. 实施计划

### Phase 1: 基础架构（1周）

#### Week 1: 数据库与核心API

**Day 1-2: 数据库设计与实现**

```bash
# 创建商家直连数据库schema
cd zzgate/db/sql
cp 011_merchant_schema.sql.template 011_merchant_schema.sql
cp 012_merchant_products_schema.sql.template 012_merchant_products_schema.sql
cp 013_merchant_orders_schema.sql.template 013_merchant_orders_schema.sql
cp 014_ai_configs_schema.sql.template 014_ai_configs_schema.sql

# 运行迁移
cd /Users/kk/AI_Workspace/zezong-zhiguan/zzgate
alembic upgrade head
```

**Day 3-4: 核心服务实现**

```python
# 创建 zzgate/src/zzgate/services/direct_conn.py
# 实现：
# - MerchantStore（商家数据访问层）
# - ProductStore（商品数据访问层）
# - OrderStore（订单数据访问层）
# - DirectConnService（核心业务逻辑）
```

**Day 5: API路由实现**

```python
# 创建 zzgate/src/zzgate/api/v1/direct.py
# 实现：
# - 商家管理 API
# - 商品目录 API
# - 订单管理 API
# - AI能力 API
```

**Day 6-7: 测试与文档**

```bash
# 运行单元测试
cd zzgate
pytest tests/unit/test_direct_conn.py

# 创建 API 文档
# publish/openapi-direct-v1.json
# publish/README-direct.md
```

### Phase 2: 核心功能（2周）

#### Week 2-3: 商家建店与商品目录

**功能点：**
1. 商家快速建店（基于ERP商品数据）
2. 商品目录同步（ERP ↔ 商家直连）
3. AI生成商品描述
4. 商品搜索与筛选

**实现：**
```python
# zzgate/src/zzgate/services/direct_conn.py
class MerchantStore:
    async def create_merchant(self, tenant_id, data):
        # 创建商家，自动生成 merchant_code
        pass
    
    async def sync_merchant_products(self, merchant_id):
        # 从ERP同步商品到商家目录
        pass

class ProductStore:
    async def ai_generate_desc(self, product_name, category, ingredients):
        # 调用AI生成商品描述
        pass
```

#### Week 4: 订单处理与AI接单

**功能点：**
1. 订单接收（支持多种渠道）
2. AI自动接单
3. 订单状态管理
4. 物流跟踪

**实现：**
```python
# zzgate/src/zzgate/services/direct_conn.py
class OrderStore:
    async def create_order(self, tenant_id, data):
        # 创建订单，AI自动生成订单号
        pass
    
    async def auto_accept_order(self, order_id):
        # AI自动接单
        pass
    
    async def generate_order_summary(self, order_id):
        # AI生成订单摘要
        pass
```

### Phase 3: 高级功能（2周）

#### Week 5-6: AI营销与财务

**功能点：**
1. AI营销文案生成
2. AI财务分析
3. 客户画像与推荐
4. 订单数据分析

**实现：**
```python
# zzgate/src/zzgate/services/direct_conn.py
class MarketingService:
    async def generate_marketing_content(self, merchant_id, campaign_type):
        # 生成营销文案
        pass

class FinanceService:
    async def generate_finance_report(self, merchant_id, date_range):
        # 生成财务报表
        pass
```

#### Week 7: 支付与配送集成

**功能点：**
1. 支付方式集成（微信/支付宝）
2. 配送系统集成（顺丰/达达）
3. 订单状态同步
4. 配送状态跟踪

---

## 4. 收费模式

### 4.1 收费结构

| 版本 | 价格 | 功能 features |
|------|------|---------------|
| **基础开店版** | 免费 | • 商家建店<br>• 商品目录<br>• 基础订单管理 |
| **专业经营版** | 399元/年 | • 基础版全部功能<br>• AI自动接单<br>• AI商品描述<br>• 订单数据分析 |
| **AI经营版** | 999元/年 | • 专业版全部功能<br>• AI自动营销<br>• AI财务分析<br>• 客户画像推荐 |
| **连锁企业版** | 2999元/年起 | • AI经营版全部功能<br>• 多门店管理<br>• 数据看板<br>• 私有化部署 |

### 4.2 订单服务费

| 订单类型 | 服务费 | 说明 |
|---------|--------|------|
| 本地配送订单 | 0.3元/单 | 配送距离 < 5公里 |
| 远程配送订单 | 0.5元/单 | 配送距离 ≥ 5公里 |
| 到店自提订单 | 0.1元/单 | 无配送服务 |
| 工业品订单 | 0.5% | 订单金额 ≥ 1000元 |

### 4.3 收入模型

**假设：**
- 活跃商家数量：1000家
- 平均每家商家每天订单数：30单
- 订单服务费：0.3元/单

**计算：**
```
每日订单服务收入 = 1000家 * 30单/家 * 0.3元/单 = 9000元
年订单服务收入 = 9000元/天 * 365天 = 328.5万元
```

---

## 5. 技术亮点

### 5.1 AI能力集成

```python
# zzgate/src/zzgate/services/direct_conn.py
class AIService:
    """AI能力服务层"""
    
    def __init__(self):
        # 支持多种AI模型
        self.models = {
            'qwen': QwenAI(),
            'deepseek': DeepSeekAI(),
            'gemini': GeminiAI()
        }
    
    async def generate_product_desc(self, product_name, category, ingredients, model='qwen'):
        """AI生成商品描述"""
        prompt = f"""
        请为以下商品生成一段吸引人的描述：
        商品名称：{product_name}
        商品分类：{category}
        主要原料：{ingredients}
        
        要求：
        1. 突出商品特色
        2. 强调食材新鲜
        3. 字数控制在100字以内
        4. 使用口语化表达
        """
        
        ai = self.models[model]
        return await ai.generate(prompt)
    
    async def analyze_order(self, order, model='qwen'):
        """AI分析订单"""
        prompt = f"""
        请分析以下订单：
        {json.dumps(order, ensure_ascii=False)}
        
        请提供：
        1. 订单摘要
        2. AI推荐搭配商品
        3. 预计完成时间
        """
        
        ai = self.models[model]
        return await ai.generate(prompt)
```

### 5.2 数据同步机制

```python
# zzgate/src/zzgate/services/direct_conn.py
class DataSyncService:
    """ERP ↔ 商家直连数据同步"""
    
    async def sync_merchant_to_erpsystem(self, merchant):
        """同步商家数据到ERP系统"""
        # 调用ZZERP API创建商家档案
        pass
    
    async def sync_products_to_merchant(self, merchant_id, products):
        """同步商品到商家目录"""
        # 批量插入/更新商品
        pass
    
    async def sync_orders_to_erpsystem(self, orders):
        """同步订单到ERP系统"""
        # 批量创建订单
        pass
```

### 5.3 安全与风控

```python
# zzgate/src/zzgate/services/direct_conn.py
class SecurityService:
    """安全与风控服务"""
    
    async def validate_order(self, order):
        """订单风控验证"""
        # 检查订单异常
        pass
    
    async def detect_fraud(self, order):
        """ fraud detection"""
        # 识别欺诈订单
        pass
    
    async def rate_limit(self, tenant_id):
        """配额限制"""
        # 检查API调用频率
        pass
```

---

## 6. 部署方案

### 6.1 本地开发环境

```bash
# 启动 zzgate 服务
cd zzgate
bash deploy/start_local.sh

# 访问 API
# http://127.0.0.1:8000/api/direct/v1/health
```

### 6.2 生产环境

```bash
# 部署到 VPS
cd zzgate
bash deploy/deploy_production.sh

# 访问 API
# https://direct.zzjt.net/api/direct/v1/health
```

---

## 7. 下一步行动

### 立即可做（今天）

1. ✅ 创建数据库 schema 文件
2. ✅ 实现核心数据模型
3. ✅ 实现基础 API 路由

### 本周计划

1. 实现商家建店功能
2. 实现商品目录同步
3. 实现订单创建功能

### 下周计划

1. 实现 AI 自动接单
2. 实现 AI 商品描述生成
3. 实现订单数据分析

---

## 8. 参考文献

1. `docs/OPEN_API.md` - 泽众智管开放 API 文档
2. `docs/VISION.md` - AI Native Group Operating System 愿景
3. `docs/ARCHITECTURE.md` - 技术架构文档
4. `product/PLUGIN_SDK.md` - 插件 SDK 文档
5. `zzgate/README.md` - ZZGate 数据网关文档

---

**文档版本**: v1.0  
**最后更新**: 2026-12-14  
**作者**: OpenClaw Agent
