-- 商家直连系统 - 商家表
-- 字段规范：蛇形命名，时间字段统一使用 TIMESTAMPTZ

CREATE TABLE IF NOT EXISTS merchants (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    merchant_code VARCHAR(50) UNIQUE NOT NULL,  -- 商家编码，格式：M-{timestamp}-{random}
    merchant_name VARCHAR(200) NOT NULL,        -- 商家名称
    category VARCHAR(100),                       -- 商家分类（餐饮/零售/服务/工业等）
    contact_person VARCHAR(100),                 -- 联系人
    phone VARCHAR(20),                           -- 联系电话
    email VARCHAR(100),                          -- 邮箱
    address TEXT,                                -- 详细地址
    longitude DECIMAL(10, 6),                    -- 经度
    latitude DECIMAL(10, 6),                     -- 纬度
    distance_to_center DECIMAL(8, 2),            -- 距离中心距离（公里）
    
    -- 商家等级
    level VARCHAR(20) DEFAULT 'basic',           -- basic/pro/enterprise
    status VARCHAR(20) DEFAULT 'active',         -- active/suspended/inactive
    
    -- AI能力
    ai_enabled BOOLEAN DEFAULT false,             -- 是否启用AI能力
    ai_model VARCHAR(50) DEFAULT 'qwen',         -- AI模型选择
    auto_accept_orders BOOLEAN DEFAULT true,     -- 自动接单
    auto_reply_enabled BOOLEAN DEFAULT false,    -- 自动回复
    payment_methods JSONB DEFAULT '[]',          -- 支付方式
    
    -- 账号信息
    wechat_mp_id VARCHAR(100),                   -- 微信公众号
    alipay_app_id VARCHAR(100),                  -- 支付宝应用ID
    qianwen_api_key VARCHAR(200),                -- 千问API密钥
    ai_config JSONB DEFAULT '{}',                -- AI配置（prompt、参数等）
    
    -- 订阅信息
    subscription_plan VARCHAR(50),               -- 订阅计划
    subscription_starts_at TIMESTAMPTZ,
    subscription_ends_at TIMESTAMPTZ,
    monthly_fee INTEGER DEFAULT 0,               -- 月费（分）
    per_order_fee INTEGER DEFAULT 0,             -- 单笔订单服务费（分）
    
    -- 统计信息
    total_orders INTEGER DEFAULT 0,
    total_revenue INTEGER DEFAULT 0,
    active_days INTEGER DEFAULT 0,
    last_order_at TIMESTAMPTZ,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_merchants_tenant ON merchants(tenant_id);
CREATE INDEX IF NOT EXISTS idx_merchants_code ON merchants(merchant_code);
CREATE INDEX IF NOT EXISTS idx_merchants_category ON merchants(category);
CREATE INDEX IF NOT EXISTS idx_merchants_location ON merchants (longitude, latitude);
CREATE INDEX IF NOT EXISTS idx_merchants_status ON merchants(status);
CREATE INDEX IF NOT EXISTS idx_merchants_level ON merchants(level);
CREATE INDEX IF NOT EXISTS idx_merchants_subscription ON merchants(subscription_plan, subscription_ends_at);

-- 创建更新时间触发器
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER trg_merchants_update
    BEFORE UPDATE ON merchants
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
