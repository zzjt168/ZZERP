/**
 * AI智管 API 路由
 * =================================
 * 包括：经营数据、沉睡客户、销售业绩、AI洞察、客户激活等
 * 
 * 数据来源：复用现有 ERP 分析接口（erp_api.py），禁止硬编码模拟数据
 */

import express from 'express';
import http from 'http';

const router = express.Router();

// ERP API 地址
const ERP_API_URL = process.env.ERP_API_URL || 'http://127.0.0.1:8765';

/** 
 * 调用 ERP API
 * 复用现有分析接口，禁止返回模拟数据
 */
async function callErpApi(path, params = {}) {
  const url = new URL(path, ERP_API_URL);
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null) {
      url.searchParams.append(key, String(value));
    }
  });
  
  return new Promise((resolve, reject) => {
    http.get(url.toString(), (res) => {
      let data = '';
      res.on('data', (chunk) => data += chunk);
      res.on('end', () => {
        try {
          resolve(JSON.parse(data));
        } catch (e) {
          reject(new Error('解析 ERP API 响应失败: ' + data));
        }
      });
    }).on('error', (err) => {
      reject(err);
    });
  });
}

/** 获取真实的经营数据总览 */
async function getRealMetrics() {
  try {
    const metrics = {
      activeCustomers: 0,      // 活跃客户数（近期有订单）
      dormantCustomers: 0,     // 沉睡客户数（55天以上无订单）
      totalCustomers: 0,       // 客户总数
      totalOrders: 0,          // 历史订单总数
      todayNewCustomers: 0,    // 今日新增客户
      todayNewOrders: 0,       // 今日新增订单
      thisMonthProfit: 0,      // 本月利润
      aiProfit: 0,             // AI贡献利润
      status: 'connected',     // 数据连接状态
    };
    
    // 1. 客户总数（从 partner 分析）
    try {
      const partnerStats = await callErpApi('/api/erp/partner-categories', { kind: 'customer' });
      if (partnerStats && partnerStats.categories) {
        metrics.totalCustomers = partnerStats.categories.length;
      }
    } catch (e) {
      console.warn('获取客户总数失败:', e.message);
    }
    
    // 2. 本月利润（从 profit-analysis）
    try {
      const profitData = await callErpApi('/api/erp/profit-analysis', { 
        dim: 'overview', 
        period: 'month',
        limit: 1 
      });
      if (profitData && profitData.rows) {
        // 计算总利润
        metrics.thisMonthProfit = profitData.rows.reduce((sum, row) => {
          return sum + (row.profit || 0);
        }, 0);
      }
    } catch (e) {
      console.warn('获取本月利润失败:', e.message);
    }
    
    // 3. 沉睡客户数（55天以上无订单）
    try {
      // 使用 partner_aging 获取最近交易天数超过55天的客户
      const agingData = await callErpApi('/api/erp/partner-aging', { 
        kind: 'customer', 
        overdue_days: 55 
      });
      metrics.dormantCustomers = Array.isArray(agingData) ? agingData.length : 0;
    } catch (e) {
      console.warn('获取沉睡客户数失败:', e.message);
    }
    
    // 4. 活跃客户数（近期有订单）
    try {
      const customerData = await callErpApi('/api/erp/customer-analysis', { 
        period: 'month',
        limit: 10000 
      });
      if (customerData && customerData.rows) {
        // 统计有交易记录的客户
        metrics.activeCustomers = customerData.rows.filter(row => 
          row && row.length > 1 && (row[1] || 0) > 0
        ).length;
      }
    } catch (e) {
      console.warn('获取活跃客户数失败:', e.message);
    }
    
    // 5. 今日新增订单（从订单执行统计）
    try {
      const orderExec = await callErpApi('/api/erp/order-exec', { 
        type: 'so',
        limit: 1000 
      });
      if (orderExec && orderExec.rows) {
        const today = new Date().toISOString().split('T')[0];
        metrics.todayNewOrders = orderExec.rows.filter(row => 
          row && row.created_at && row.created_at.startsWith(today)
        ).length;
      }
    } catch (e) {
      console.warn('获取今日新增订单失败:', e.message);
    }
    
    // 6. 历史订单总数
    try {
      const allOrders = await callErpApi('/api/erp/order-exec', { 
        type: 'so',
        limit: 100000 
      });
      metrics.totalOrders = allOrders?.rows?.length || 0;
    } catch (e) {
      console.warn('获取历史订单总数失败:', e.message);
    }
    
    // 7. 今日新增客户
    try {
      const partnerStats = await callErpApi('/api/erp/partner-categories', { kind: 'customer' });
      if (partnerStats && partnerStats.rows) {
        const today = new Date().toISOString().split('T')[0];
        metrics.todayNewCustomers = partnerStats.rows.filter(row => 
          row && row.created_at && row.created_at.startsWith(today)
        ).length;
      }
    } catch (e) {
      console.warn('获取今日新增客户失败:', e.message);
    }
    
    // 8. AI 贡献利润（暂为占位，后续实现）
    metrics.aiProfit = 0;
    
    return metrics;
  } catch (error) {
    console.error('获取经营数据失败:', error);
    return {
      activeCustomers: 0,
      dormantCustomers: 0,
      totalCustomers: 0,
      totalOrders: 0,
      todayNewCustomers: 0,
      todayNewOrders: 0,
      thisMonthProfit: 0,
      aiProfit: 0,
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

/** 获取55天沉睡客户列表（真实数据） */
router.get('/dormant-customers', async (req, res) => {
  try {
    const page = parseInt(req.query.page) || 1;
    const pageSize = parseInt(req.query.pageSize) || 20;
    
    // 调用 ERP 的 partner_aging 接口获取沉睡客户
    const agingData = await callErpApi('/api/erp/partner-aging', { 
      kind: 'customer', 
      overdue_days: 55 
    });
    
    // 分页
    const start = (page - 1) * pageSize;
    const end = start + pageSize;
    const paginated = agingData?.slice(start, end) || [];
    
    // 格式化输出
    const customers = (paginated || []).map(item => ({
      name: item?.partner_name || item?.name || '未知客户',
      lastOrder: item?.last_order_date || item?.last_date || '',
      profit: item?.balance || item?.amount || 0,
      overdue_days: item?.overdue_days || 0,
    }));
    
    res.json({
      ok: true,
      customers,
      total: agingData?.length || 0,
      page,
      pageSize,
    });
  } catch (error) {
    console.error('获取沉睡客户失败:', error);
    res.status(500).json({
      ok: false,
      error: error.message,
    });
  }
});

/** 获取销售业绩 TOP10（真实数据） */
router.get('/top-sellers', async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 10;
    const period = req.query.period || 'month';
    
    // 调用 ERP 的 profit-analysis 接口
    const profitData = await callErpApi('/api/erp/profit-analysis', { 
      dim: 'salesperson', 
      period,
      limit 
    });
    
    const sellers = (profitData?.rows || []).map(row => ({
      name: row?.salesperson || row?.name || '未知销售员',
      orderCount: row?.bill_cnt || 0,
      qty: row?.qty || 0,
      amount: row?.amt || 0,
      costAmount: row?.cost_amt || 0,
      profit: row?.profit || (row?.amt || 0) - (row?.cost_amt || 0),
    }));
    
    res.json({
      ok: true,
      sellers,
      total: profitData?.rows?.length || 0,
      period,
    });
  } catch (error) {
    console.error('获取销售业绩失败:', error);
    res.status(500).json({
      ok: false,
      error: error.message,
    });
  }
});

/** 单客户激活（修复调用错误） */
router.post('/activate/:customerId', async (req, res) => {
  try {
    const { customerId } = req.params;
    const { message } = req.body || {};
    
    // 检查权限
    if (!req.user) {
      return res.status(401).json({
        ok: false,
        error: '未授权，请登录',
      });
    }
    
    // 检查消息内容
    if (!message || typeof message !== 'string' || message.trim().length === 0) {
      return res.status(400).json({
        ok: false,
        error: '消息内容不能为空',
      });
    }
    
    // TODO: 调用真实的微信/短信API发送激活消息
    // 这里仅返回执行结果
    const result = {
      ok: true,
      status: 'pending', // 待执行，待消息通道授权
      customerId,
      customerName: req.body?.customerName || '未知客户',
      messageLength: message.length,
      sentAt: new Date().toISOString(),
    };
    
    res.json(result);
  } catch (error) {
    console.error('单客户激活失败:', error);
    res.status(500).json({
      ok: false,
      error: error.message,
    });
  }
});

/** 批量客户激活（修复虚假结果） */
router.post('/activate-all', async (req, res) => {
  try {
    const { message, customerIds } = req.body || {};
    
    // 检查权限
    if (!req.user) {
      return res.status(401).json({
        ok: false,
        error: '未授权，请登录',
      });
    }
    
    // 检查批量激活权限
    // 管理员（permissions: ['*']）或拥有 activate_customers 权限的用户可以执行
    const hasActivatePermission = req.user?.permissions?.includes('activate_customers') || 
                                   req.user?.permissions?.includes('*');
    if (!hasActivatePermission) {
      return res.status(403).json({
        ok: false,
        error: '无权限执行批量客户激活，请联系管理员授予 activate_customers 权限',
      });
    }
    
    // 检查消息内容
    if (!message || typeof message !== 'string' || message.trim().length === 0) {
      return res.status(400).json({
        ok: false,
        error: '消息内容不能为空',
      });
    }
    
    // 检查客户列表
    if (!Array.isArray(customerIds) || customerIds.length === 0) {
      return res.status(400).json({
        ok: false,
        error: '至少选择一个客户',
      });
    }
    
    // TODO: 调用真实的微信/短信API批量发送激活消息
    // 这里仅返回执行结果
    const result = {
      ok: true,
      status: 'pending', // 待执行，待消息通道授权
      messageLength: message.length,
      customerCount: customerIds.length,
      sentAt: new Date().toISOString(),
    };
    
    res.json(result);
  } catch (error) {
    console.error('批量客户激活失败:', error);
    res.status(500).json({
      ok: false,
      error: error.message,
    });
  }
});

/** 获取经营洞察（真实数据） */
router.get('/insights', async (req, res) => {
  try {
    const period = req.query.period || 'month';
    
    // 获取经营数据
    const metrics = await getRealMetrics();
    
    // 获取客户分析
    const customerData = await callErpApi('/api/erp/customer-analysis', { 
      period,
      limit: 100 
    });
    
    // 生成洞察
    const insights = [];
    
    // 1. 销售额趋势
    if (metrics.thisMonthProfit > 0) {
      insights.push({
        type: 'profit',
        title: '本月利润',
        value: `¥${metrics.thisMonthProfit.toLocaleString()}`,
        description: '本月已确认销售订单的总利润',
      });
    }
    
    // 2. 沉睡客户提醒
    if (metrics.dormantCustomers > 0) {
      insights.push({
        type: 'dormant',
        title: '沉睡客户提醒',
        value: `${metrics.dormantCustomers} 位`,
        description: '55天以上未下单的客户',
        action: '立即激活',
      });
    }
    
    // 3. 活跃客户数
    if (metrics.activeCustomers > 0) {
      insights.push({
        type: 'active',
        title: '活跃客户',
        value: `${metrics.activeCustomers} 位`,
        description: '本月有交易的客户',
      });
    }
    
    res.json({
      ok: true,
      period,
      metrics,
      insights,
      generatedAt: new Date().toISOString(),
    });
  } catch (error) {
    console.error('获取经营洞察失败:', error);
    res.status(500).json({
      ok: false,
      error: error.message,
    });
  }
});

export default router;
