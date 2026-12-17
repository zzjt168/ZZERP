-- ZZGate 演示数据
-- 用于测试 ZZGate 连接真实 ERP 数据库的功能

-- 客户数据
INSERT INTO partners (kind, name, contact, phone, note, created_at) VALUES
('customer', '北京科技有限公司', '张三', '13800138001', '重点客户', datetime('now')),
('customer', '上海电子有限公司', '李四', '13800138002', '大客户', datetime('now')),
('customer', '广州贸易有限公司', '王五', '13800138003', '普通客户', datetime('now')),
('supplier', '深圳供应链有限公司', '赵六', '13800138004', '主要供应商', datetime('now')),
('supplier', '杭州物资有限公司', '孙七', '13800138005', '备用供应商', datetime('now'));

-- 商品数据
INSERT INTO products (sku, name, unit, cost, price, note, created_at) VALUES
('SKU001', '笔记本电脑', '台', 5000.00, 6500.00, '高性能笔记本', datetime('now')),
('SKU002', '无线鼠标', '个', 50.00, 99.00, '人体工学鼠标', datetime('now')),
('SKU003', '机械键盘', '个', 200.00, 499.00, 'RGB背光键盘', datetime('now')),
('SKU004', '显示器', '台', 1000.00, 1599.00, '27寸4K显示器', datetime('now')),
('SKU005', 'USB-HUB', '个', 30.00, 79.00, '7口USB3.0', datetime('now'));

-- 库存数据
INSERT INTO inventory (product_id, warehouse, qty, updated_at) VALUES
(1, '默认仓', 50, datetime('now')),
(2, '默认仓', 200, datetime('now')),
(3, '默认仓', 100, datetime('now')),
(4, '默认仓', 30, datetime('now')),
(5, '默认仓', 500, datetime('now'));

-- 客户分类
UPDATE partners SET category = 'A类客户' WHERE kind = 'customer' AND name LIKE '%北京%';
UPDATE partners SET category = 'B类客户' WHERE kind = 'customer' AND name LIKE '%上海%';
UPDATE partners SET category = 'C类客户' WHERE kind = 'customer' AND name LIKE '%广州%';

-- 商品分类
UPDATE products SET category = '电子产品' WHERE sku LIKE 'SKU00%';

-- 初始库存成本
UPDATE inventory SET avg_cost = (SELECT cost FROM products WHERE products.id = inventory.product_id);
