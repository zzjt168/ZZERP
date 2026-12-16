-- 商家直连系统 - 订单表
-- 订单信息存储，支持AI接单和订单分析

CREATE TABLE IF NOT EXISTS merchant_orders (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    order_no VARCHAR(50) UNIQUE NOT NULL,        -- 订单编号
    merchant_id BIGINT NOT NULL REFERENCES merchants(id),
    customer_id BIGINT,                          -- 客户ID（可为空，匿名订单）
    
    -- 订单基本信息
    order_type VARCHAR(20) DEFAULT 'online',     -- online/offline/phone
    order_channel VARCHAR(50) DEFAULT 'wechat',  -- wechat/alipay/qianwen/custom
    order_source VARCHAR(100),                   -- 订单来源（如"微信小程序-美团"）
    
    -- 客户信息
    customer_name VARCHAR(100),                  -- 客户姓名
    customer_phone VARCHAR(20),                  -- 客户电话
    customer_address TEXT,                       -- 收货地址
    customer_note TEXT,                          -- 客户备注
    
    -- 商品明细
    items JSONB NOT NULL,                        -- 商品明细[{product_id, product_name, quantity, price, ...}]
    items_count INTEGER DEFAULT 0,               -- 商品总数
    items_total INTEGER NOT NULL,                -- 商品小计（分）
    
    -- 价格信息
    subtotal INTEGER NOT NULL,                   -- 小计（分）
    discount_amount INTEGER DEFAULT 0,           -- 优惠金额（分）
    delivery_fee INTEGER DEFAULT 0,              -- 配送费（分）
    tax_amount INTEGER DEFAULT 0,                -- 税额（分）
    total_amount INTEGER NOT NULL,               -- 订单总金额（分）
    
    -- 支付信息
    payment_method VARCHAR(50),                  -- 支付方式
    payment_status VARCHAR(20) DEFAULT 'pending',-- pending/paid/refunded
    paid_amount INTEGER DEFAULT 0,               -- 已付金额（分）
    paid_at TIMESTAMPTZ,                         -- 支付时间
    
    -- 订单状态
    status VARCHAR(20) DEFAULT 'pending',        -- pending/confirmed/delivering/delivered/completed/cancelled
    confirm_at TIMESTAMPTZ,                      -- 确认时间
    deliver_at TIMESTAMPTZ,                      -- 发货时间
    delivered_at TIMESTAMPTZ,                    -- 完成时间
    cancel_at TIMESTAMPTZ,                       -- 取消时间
    cancel_reason TEXT,                          -- 取消原因
    
    -- 物流信息
    logistics_company VARCHAR(100),              -- 物流公司
    logistics_no VARCHAR(100),                   -- 物流单号
    estimated_delivery_at TIMESTAMPTZ,           -- 预计送达时间
    
    -- AI信息
    ai_order_summary TEXT,                       -- AI生成订单摘要
    ai_recommend_products JSONB DEFAULT '[]',    -- AI推荐商品
    ai_discount_eligible BOOLEAN DEFAULT false,  -- AI优惠资格
    ai_discount_amount INTEGER DEFAULT 0,        -- AI优惠金额
    
    -- 审计信息
    created_by VARCHAR(100),                     -- 创建人
    confirmed_by VARCHAR(100),                   -- 确认人
    completed_by VARCHAR(100),                   -- 完成人
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_merchant_orders_tenant ON merchant_orders(tenant_id);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_no ON merchant_orders(order_no);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_merchant ON merchant_orders(merchant_id);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_customer ON merchant_orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_channel ON merchant_orders(order_channel);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_status ON merchant_orders(status);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_payment ON merchant_orders(payment_status);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_date ON merchant_orders(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_merchant_orders_amount ON merchant_orders(total_amount);

-- 创建更新时间触发器
CREATE TRIGGER trg_merchant_orders_update
    BEFORE UPDATE ON merchant_orders
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
