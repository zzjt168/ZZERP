-- 商家直连系统 - AI配置表
-- 存储商家的AI能力配置（prompt、参数、模型选择等）

CREATE TABLE IF NOT EXISTS ai_configs (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id),
    config_type VARCHAR(50) NOT NULL,            -- prompt/product_desc/order_summary等
    config_name VARCHAR(100) NOT NULL,           -- 配置名称
    config_content JSONB NOT NULL,               -- 配置内容
    is_default BOOLEAN DEFAULT false,            -- 是否默认配置
    usage_count INTEGER DEFAULT 0,               -- 使用次数
    last_used_at TIMESTAMPTZ,                    -- 最后使用时间
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    UNIQUE(tenant_id, merchant_id, config_type, config_name)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_ai_configs_tenant ON ai_configs(tenant_id);
CREATE INDEX IF NOT EXISTS idx_ai_configs_merchant ON ai_configs(merchant_id);
CREATE INDEX IF NOT EXISTS idx_ai_configs_type ON ai_configs(config_type);

-- 创建更新时间触发器
CREATE TRIGGER trg_ai_configs_update
    BEFORE UPDATE ON ai_configs
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
