-- 商家直连系统 - 商品目录表
-- 商品信息存储，支持AI生成描述和标签

CREATE TABLE IF NOT EXISTS merchant_products (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id),
    product_code VARCHAR(100) NOT NULL,          -- 商品编码
    product_name VARCHAR(200) NOT NULL,          -- 商品名称
    category_id BIGINT,                          -- 商品分类ID（关联商品中心）
    category_path VARCHAR(500),                  -- 商品分类路径
    
    -- 商品信息
    description TEXT,                            -- 商品描述
    short_description VARCHAR(500),              -- 短描述
    main_image_url VARCHAR(500),                 -- 主图URL
    images JSONB DEFAULT '[]',                   -- 多图
    unit VARCHAR(20) DEFAULT '件',               -- 单位
    
    -- 价格信息
    original_price INTEGER NOT NULL,             -- 原价（分）
    discounted_price INTEGER,                    -- 折后价（分）
    min_order_qty INTEGER DEFAULT 1,             -- 最小起订量
    stock_qty INTEGER DEFAULT 0,                 -- 库存数量
    safety_stock INTEGER DEFAULT 10,             -- 安全库存
    
    -- 服务信息
    has_delivery BOOLEAN DEFAULT true,           -- 是否支持配送
    delivery_fee INTEGER DEFAULT 0,              -- 配送费（分）
    delivery_time VARCHAR(50),                   -- 配送时间（如"30分钟送达"）
    has_pickup BOOLEAN DEFAULT false,            -- 是否支持自提
    pickup_location VARCHAR(200),                -- 自提点
    
    -- 排序与展示
    display_order INTEGER DEFAULT 0,             -- 显示顺序
    is_popular BOOLEAN DEFAULT false,            -- 是否热门
    is_recommend BOOLEAN DEFAULT false,          -- 是否推荐
    is_new BOOLEAN DEFAULT false,                -- 是否新品
    
    -- 状态
    status VARCHAR(20) DEFAULT 'active',         -- active/suspended/discontinued
    approved BOOLEAN DEFAULT false,              -- 是否审核通过
    
    -- AI信息
    ai_generated_desc TEXT,                      -- AI生成描述
    ai_recommend_tags JSONB DEFAULT '[]',        -- AI推荐标签
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    
    UNIQUE(tenant_id, merchant_id, product_code)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_merchant_products_tenant ON merchant_products(tenant_id);
CREATE INDEX IF NOT EXISTS idx_merchant_products_merchant ON merchant_products(merchant_id);
CREATE INDEX IF NOT EXISTS idx_merchant_products_category ON merchant_products(category_id);
CREATE INDEX IF NOT EXISTS idx_merchant_products_status ON merchant_products(status);
CREATE INDEX IF NOT EXISTS idx_merchant_products_popular ON merchant_products(is_popular);
CREATE INDEX IF NOT EXISTS idx_merchant_products_recommend ON merchant_products(is_recommend);
CREATE INDEX IF NOT EXISTS idx_merchant_products_stock ON merchant_products(stock_qty);
CREATE INDEX IF NOT EXISTS idx_merchant_products_location ON merchant_products USING gist (point(longitude, latitude));

-- 创建更新时间触发器
CREATE TRIGGER trg_merchant_products_update
    BEFORE UPDATE ON merchant_products
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
