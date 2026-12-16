-- 商家直连系统初始化 SQL
-- 包含所有必要的表结构和初始数据

-- 开始事务
BEGIN;

-- 创建时间更新触发器函数（如果不存在）
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- 商家表
CREATE TABLE IF NOT EXISTS merchants (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    merchant_code VARCHAR(50) UNIQUE NOT NULL,
    merchant_name VARCHAR(200) NOT NULL,
    category VARCHAR(100),
    contact_person VARCHAR(100),
    phone VARCHAR(20),
    email VARCHAR(100),
    address TEXT,
    longitude DECIMAL(10, 6),
    latitude DECIMAL(10, 6),
    distance_to_center DECIMAL(8, 2),
    level VARCHAR(20) DEFAULT 'basic',
    status VARCHAR(20) DEFAULT 'active',
    ai_enabled BOOLEAN DEFAULT false,
    ai_model VARCHAR(50) DEFAULT 'qwen',
    auto_accept_orders BOOLEAN DEFAULT true,
    auto_reply_enabled BOOLEAN DEFAULT false,
    payment_methods JSONB DEFAULT '[]',
    wechat_mp_id VARCHAR(100),
    alipay_app_id VARCHAR(100),
    qianwen_api_key VARCHAR(200),
    ai_config JSONB DEFAULT '{}',
    subscription_plan VARCHAR(50),
    subscription_starts_at TIMESTAMPTZ,
    subscription_ends_at TIMESTAMPTZ,
    monthly_fee INTEGER DEFAULT 0,
    per_order_fee INTEGER DEFAULT 0,
    total_orders INTEGER DEFAULT 0,
    total_revenue INTEGER DEFAULT 0,
    active_days INTEGER DEFAULT 0,
    last_order_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- 商品表
CREATE TABLE IF NOT EXISTS merchant_products (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id),
    product_code VARCHAR(100) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    category_id BIGINT,
    category_path VARCHAR(500),
    description TEXT,
    short_description VARCHAR(500),
    main_image_url VARCHAR(500),
    images JSONB DEFAULT '[]',
    unit VARCHAR(20) DEFAULT '件',
    original_price INTEGER NOT NULL,
    discounted_price INTEGER,
    min_order_qty INTEGER DEFAULT 1,
    stock_qty INTEGER DEFAULT 0,
    safety_stock INTEGER DEFAULT 10,
    has_delivery BOOLEAN DEFAULT true,
    delivery_fee INTEGER DEFAULT 0,
    delivery_time VARCHAR(50),
    has_pickup BOOLEAN DEFAULT false,
    pickup_location VARCHAR(200),
    display_order INTEGER DEFAULT 0,
    is_popular BOOLEAN DEFAULT false,
    is_recommend BOOLEAN DEFAULT false,
    is_new BOOLEAN DEFAULT false,
    status VARCHAR(20) DEFAULT 'active',
    approved BOOLEAN DEFAULT false,
    ai_generated_desc TEXT,
    ai_recommend_tags JSONB DEFAULT '[]',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    UNIQUE(tenant_id, merchant_id, product_code)
);

-- 订单表
CREATE TABLE IF NOT EXISTS merchant_orders (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    order_no VARCHAR(50) UNIQUE NOT NULL,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id),
    customer_id BIGINT,
    order_type VARCHAR(20) DEFAULT 'online',
    order_channel VARCHAR(50) DEFAULT 'wechat',
    order_source VARCHAR(100),
    customer_name VARCHAR(100),
    customer_phone VARCHAR(20),
    customer_address TEXT,
    customer_note TEXT,
    items JSONB NOT NULL,
    items_count INTEGER DEFAULT 0,
    items_total INTEGER NOT NULL,
    subtotal INTEGER NOT NULL,
    discount_amount INTEGER DEFAULT 0,
    delivery_fee INTEGER DEFAULT 0,
    tax_amount INTEGER DEFAULT 0,
    total_amount INTEGER NOT NULL,
    payment_method VARCHAR(50),
    payment_status VARCHAR(20) DEFAULT 'pending',
    paid_amount INTEGER DEFAULT 0,
    paid_at TIMESTAMPTZ,
    status VARCHAR(20) DEFAULT 'pending',
    confirm_at TIMESTAMPTZ,
    deliver_at TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ,
    cancel_at TIMESTAMPTZ,
    cancel_reason TEXT,
    logistics_company VARCHAR(100),
    logistics_no VARCHAR(100),
    estimated_delivery_at TIMESTAMPTZ,
    ai_order_summary TEXT,
    ai_recommend_products JSONB DEFAULT '[]',
    ai_discount_eligible BOOLEAN DEFAULT false,
    ai_discount_amount INTEGER DEFAULT 0,
    created_by VARCHAR(100),
    confirmed_by VARCHAR(100),
    completed_by VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- AI配置表
CREATE TABLE IF NOT EXISTS ai_configs (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id),
    config_type VARCHAR(50) NOT NULL,
    config_name VARCHAR(100) NOT NULL,
    config_content JSONB NOT NULL,
    is_default BOOLEAN DEFAULT false,
    usage_count INTEGER DEFAULT 0,
    last_used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(tenant_id, merchant_id, config_type, config_name)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_merchants_tenant ON merchants(tenant_id);
CREATE INDEX IF NOT EXISTS idx_merchants_code ON merchants(merchant_code);
CREATE INDEX IF NOT EXISTS idx_merchants_category ON merchants(category);
CREATE INDEX IF NOT EXISTS idx_merchants_location ON merchants (longitude, latitude);
CREATE INDEX IF NOT EXISTS idx_merchants_status ON merchants(status);
CREATE INDEX IF NOT EXISTS idx_merchants_level ON merchants(level);
CREATE INDEX IF NOT EXISTS idx_merchants_subscription ON merchants(subscription_plan, subscription_ends_at);

CREATE INDEX IF NOT EXISTS idx_merchant_products_tenant ON merchant_products(tenant_id);
CREATE INDEX IF NOT EXISTS idx_merchant_products_merchant ON merchant_products(merchant_id);
CREATE INDEX IF NOT EXISTS idx_merchant_products_category ON merchant_products(category_id);
CREATE INDEX IF NOT EXISTS idx_merchant_products_status ON merchant_products(status);
CREATE INDEX IF NOT EXISTS idx_merchant_products_popular ON merchant_products(is_popular);
CREATE INDEX IF NOT EXISTS idx_merchant_products_recommend ON merchant_products(is_recommend);
CREATE INDEX IF NOT EXISTS idx_merchant_products_stock ON merchant_products(stock_qty);

CREATE INDEX IF NOT EXISTS idx_merchant_orders_tenant ON merchant_orders(tenant_id);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_no ON merchant_orders(order_no);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_merchant ON merchant_orders(merchant_id);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_customer ON merchant_orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_channel ON merchant_orders(order_channel);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_status ON merchant_orders(status);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_payment ON merchant_orders(payment_status);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_date ON merchant_orders(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_amount ON merchant_orders(total_amount);

CREATE INDEX IF NOT EXISTS idx_ai_configs_tenant ON ai_configs(tenant_id);
CREATE INDEX IF NOT EXISTS idx_ai_configs_merchant ON ai_configs(merchant_id);
CREATE INDEX IF NOT EXISTS idx_ai_configs_type ON ai_configs(config_type);

-- 创建触发器
CREATE TRIGGER trg_merchants_update
    BEFORE UPDATE ON merchants
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_merchant_products_update
    BEFORE UPDATE ON merchant_products
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_merchant_orders_update
    BEFORE UPDATE ON merchant_orders
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_ai_configs_update
    BEFORE UPDATE ON ai_configs
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- 提交事务
COMMIT;
