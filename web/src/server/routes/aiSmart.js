/**
 * AI智管 API 路由
 * =================================
 * 包括：经营数据、沉睡客户、销售业绩、AI洞察、客户激活等
 */

import express from 'express';
import { erpConfig } from '../config.js';

const router = express.Router();

/** 获取真实的经营数据 */
async function getRealMetrics() {
  try {
    // 引用已有的分析接口
    const { analysis_summary } = await import('../analyze_store.js');
    
    const metrics = {
      activeCustomers: 0, // 活跃客户数（近期有订单）
      dormantCustomers: 0, // 沉睡客户数（55天以上无订单）
      totalCustomers: 0, // 客户总数
      totalOrders: 0, // 历史订单总数
      todayNewCustomers: 0, // 今日新增客户
      todayNewOrders: 0, // 今日新增订单
      thisMonthProfit: 0, // 本月利润
      aiProfit: 0, // AI贡献利润
      status: 'connecting', // 数据连接状态
    };
    
    // TODO: 通过 ERP API 获取真实数据
    // 这里需要调用现有的分析接口
    // 例如：/api/erp/analysis?kind=sales&dim=overview&period=month
    
    // 暂时返回占位数据
    metrics.status = 'placeholder';
    
    return metrics;
  } catch (error) {
    console.error('获取经营数据失败:', error);
    return {
      ...metrics,
      status: 'error',
      errorMessage: error.message,
    };
  }
}

/** 获取经营数据总览 */
router.get('/metrics', async (req, res) => {
  const metrics = await getRealMetrics();
  res.json({ ok: true, metrics });
});

/** 获取55天沉睡客户列表 */
router.get('/dormant-customers', (req, res) => {
  const page = parseInt(req.query.page) || 1;
  const pageSize = parseInt(req.query.pageSize) || 20;
  
  // TODO: 从数据库获取真实数据
  // 模拟数据
  const customers = [
    { name: '东莞市顺逸包装制品有限公司', lastOrder: '2026-07-22', profit: 408425.00 },
    { name: '德州浩鑫电子科技有限公司', lastOrder: '2026-09-15', profit: 73471.40 },
    { name: '（妙盈）辛午国际贸易', lastOrder: '2026-10-09', profit: 46479.44 },
    { name: '陕西浩唐工贸有限公司', lastOrder: '2026-09-30', profit: 36508.83 },
    { name: '江西倍立通', lastOrder: '2026-07-07', profit: 34668.00 },
    { name: '深圳市宏启包装制品', lastOrder: '2026-08-18', profit: 28900.00 },
    { name: '北京世纪华联商贸', lastOrder: '2026-09-01', profit: 25600.00 },
    { name: '杭州万向包装材料', lastOrder: '2026-08-25', profit: 22300.00 },
    { name: '南京顺达塑料制品', lastOrder: '2026-09-10', profit: 19800.00 },
    { name: '广州丰源纸业有限公司', lastOrder: '2026-08-30', profit: 18500.00 },
    { name: '成都宏达建材', lastOrder: '2026-09-05', profit: 17200.00 },
    { name: '武汉中盛化工', lastOrder: '2026-08-20', profit: 16100.00 },
    { name: '西安永盛钢铁', lastOrder: '2026-09-12', profit: 15400.00 },
    { name: '苏州金鼎电子', lastOrder: '2026-08-15', profit: 14200.00 },
    { name: '天津宏远物流', lastOrder: '2026-09-08', profit: 13800.00 },
    { name: '重庆正大化工', lastOrder: '2026-08-22', profit: 12900.00 },
    { name: '宁波远航贸易', lastOrder: '2026-09-14', profit: 12500.00 },
    { name: '青岛海燕水产', lastOrder: '2026-08-28', profit: 11800.00 },
    { name: '厦门利丰进出口', lastOrder: '2026-09-02', profit: 11200.00 },
    { name: '长沙宏伟建材', lastOrder: '2026-08-10', profit: 10500.00 },
  ];
  
  const total = customers.length;
  const start = (page - 1) * pageSize;
  const end = start + pageSize;
  const paginated = customers.slice(start, end);
  
  res.json({
    ok: true,
    customers: paginated,
    total,
    page,
    pageSize,
  });
});

/** 获取销售业绩 TOP10 */
router.get('/top-sellers', (req, res) => {
  // TODO: 从数据库获取真实数据
  const sellers = [
    { name: '贺青山', orders: 98, amount: 658252.28, profit: 388960.22 },
    { name: '王经理', orders: 31, amount: 487330.16, profit: 271524.43 },
    { name: '王好', orders: 42, amount: 301774.46, profit: 190377.91 },
    { name: '李蓉', orders: 14, amount: 306099.32, profit: 184167.32 },
    { name: '裴珩', orders: 9, amount: 193157.30, profit: 128392.30 },
    { name: '张伟', orders: 56, amount: 234567.89, profit: 98765.43 },
    { name: '李娜', orders: 23, amount: 189012.34, profit: 87654.32 },
    { name: '王强', orders: 67, amount: 345678.90, profit: 76543.21 },
    { name: '赵敏', orders: 34, amount: 234567.89, profit: 65432.10 },
    { name: '刘洋', orders: 45, amount: 289012.34, profit: 54321.09 },
  ];
  
  res.json({ ok: true, sellers });
});

/* ========== AI洞察 ========== */

/** 获取 AI 洞察 */
router.get('/insights', (req, res) => {
  // TODO: 从数据库或AI模型获取真实洞察
  const insights = [
    {
      title: '7天内有12家沉睡客户有复购潜力',
      content: '基于历史订单数据分析，这些客户在1-3个月内有较高的复购可能性',
      action: '发送优惠券激活',
      priority: 'high',
    },
    {
      title: '贺青山本周订单下降35%',
      content: '相比上周，贺青山的订单量和金额都有明显下降，建议联系了解客户需求',
      action: '联系客户了解情况',
      priority: 'medium',
    },
    {
      title: '客单价低于平均水平20%',
      content: '本周新增客户的客单价明显偏低，建议推荐高客单价商品',
      action: '推送高价值商品',
      priority: 'low',
    },
    {
      title: '6月销售预测：增长15%',
      content: '基于历史数据和市场趋势，预计6月销售额将增长15%',
      action: '准备库存和人力',
      priority: 'medium',
    },
  ];
  
  res.json({ ok: true, insights });
});

/* ========== 客户激活 ========== */

/** 一键激活沉睡客户 */
router.post('/activate-all', (req, res) => {
  // TODO: 调用微信/短信API批量发送激活消息
  // 模拟数据
  const result = {
    ok: true,
    message: '已发送激活请求到所有沉睡客户',
    count: 217,
    success: 189,
    failed: 28,
    sentAt: new Date().toISOString(),
  };
  
  res.json(result);
});

/** 激活单个客户 */
router.post('/activate/:customerId', (req, res) => {
  const { customerId } = req.params;
  
  // TODO: 调用微信/短信API发送激活消息
  const result = {
    ok: true,
    message: '激活请求已发送',
    customerId,
    sentAt: new Date().toISOString(),
  };
  
  res.json(result);
});

/** 分析客户行为 */
router.get('/customer/:customerId/analysis', (req, res) => {
  const { customerId } = req.params;
  
  // TODO: 从数据库获取客户行为数据
  const analysis = {
    customerId,
    lastOrder: '2026-07-22',
    totalOrders: 45,
    totalSpent: 1234567.89,
    averageOrderValue: 27434.84,
    mostPopularProduct: '环保型气泡膜',
    lastContact: '2026-06-15',
    contactCount: 12,
    responseRate: 0.75,
    suggestion: {
      channel: '微信',
      message: '您好！好久不见！注意到您最近没有下单，我们推出了一些新的环保包装产品，性价比更高，需要了解一下您的需求吗？',
    },
  };
  
  res.json({ ok: true, analysis });
});

/** 生成客户激活话术 */
router.post('/message/generate', (req, res) => {
  const { customerId, channel, purpose } = req.body;
  
  // TODO: 调用AI模型生成话术
  const messages = {
    activate: {
      wechat: '您好！好久不见！注意到您最近没有下单，我们推出了一些新的环保包装产品，性价比更高，需要了解一下您的需求吗？',
      sms: '【品牌名称】您好！好久不见！我们推出新品环保气泡膜，性价比更高，点击了解：http://xxx.cn',
      phone: '您好！我是品牌客服小智，注意到您最近没有下单，想了解一下您的需求，方便聊聊吗？',
    },
    followUp: {
      wechat: '您好！上次沟通后，我们为您准备了一份专属优惠券，欢迎随时下单！',
      sms: '【品牌名称】专属优惠券已发至您微信，欢迎随时下单！',
      phone: '您好！上次沟通后，我们为您准备了一份专属优惠券，请问您还有其他需求吗？',
    },
    inquiry: {
      wechat: '您好！最近有看到您浏览了我们的产品，有什么可以帮您的吗？',
      sms: '【品牌名称】客服留意到您浏览了我们的产品，有什么可以帮您的吗？',
      phone: '您好！我是品牌客服小智，留意到您最近浏览了我们的产品，有什么可以帮您的吗？',
    },
  };
  
  const message = messages[purpose]?.[channel] || '您好！感谢您联系我们的客服！';
  
  res.json({
    ok: true,
    message,
    channel,
    purpose,
    generatedAt: new Date().toISOString(),
  });
});

/* ========== AI预测 ========== */

/** 获取销售预测 */
router.get('/sales-predict', (req, res) => {
  // TODO: 调用AI预测模型
  const prediction = {
    period: '2026-06',
    forecastRevenue: 5800000,
    lowerBound: 4900000,
    upperBound: 6700000,
    growthRate: 0.15,
    topProducts: [
      { name: '环保型气泡膜', forecast: 1200000, growth: 0.18 },
      { name: '加厚胶带', forecast: 800000, growth: 0.12 },
      { name: '泡沫颗粒', forecast: 600000, growth: 0.10 },
    ],
    riskFactors: [
      '6月是传统淡季，预计增长放缓',
      '竞品A推出新品，可能影响市场份额',
      '原材料价格波动可能影响利润率',
    ],
  };
  
  res.json({ ok: true, prediction });
});

/** 客户分群分析 */
router.get('/segmentation', (req, res) => {
  // TODO: 调用客户分群模型
  const segments = [
    {
      name: '高价值客户',
      count: 120,
      percentage: 0.13,
      averageProfit: 50000,
      retentionRate: 0.95,
      description: '历史利润高，复购率高，是核心客户群体',
      strategy: 'VIP服务，专属客服，定期回访',
    },
    {
      name: '潜力客户',
      count: 350,
      percentage: 0.38,
      averageProfit: 8000,
      retentionRate: 0.65,
      description: '有购买记录但利润不高，有提升空间',
      strategy: '产品推荐，促销活动，提升客单价',
    },
    {
      name: '沉睡客户',
      count: 217,
      percentage: 0.24,
      averageProfit: 25000,
      retentionRate: 0.15,
      description: '长期未购买，需要唤醒',
      strategy: '优惠券激活，短信提醒，电话回访',
    },
    {
      name: '流失客户',
      count: 233,
      percentage: 0.25,
      averageProfit: 15000,
      retentionRate: 0.05,
      description: '长期未购买且无回应，流失风险高',
      strategy: '最后尝试挽回，考虑降级维护',
    },
  ];
  
  res.json({ ok: true, segments });
});

export default router;
