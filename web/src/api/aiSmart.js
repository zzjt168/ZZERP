import http from './http';
import { asArray, asObj } from '@/utils/safe';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.need = j && j.need;
    throw e;
  }
  return j;
}

/**
 * AI智管 API - 经营指挥中心
 * 包括：经营数据、沉睡客户、销售业绩、AI洞察、客户激活等
 */

/* ========== 经营数据 ========== */

/** 获取经营数据总览 */
export async function fetchMetrics() {
  const j = unwrap(await http.get('/api/ai/metrics'));
  return asObj(j.metrics || j);
}

/** 获取55天沉睡客户列表 */
export async function fetchDormantCustomers(page = 1, pageSize = 20) {
  const j = unwrap(await http.get(`/api/ai/dormant-customers?page=${page}&pageSize=${pageSize}`));
  return {
    list: asArray(j.customers || j),
    total: j.total || (Array.isArray(j.customers || j) ? (j.customers || j).length : 0),
    page: j.page || page,
    pageSize: j.pageSize || pageSize
  };
}

/** 获取销售业绩 TOP10 */
export async function fetchTopSellers() {
  const j = unwrap(await http.get('/api/ai/top-sellers'));
  return asArray(j.sellers || j);
}

/* ========== AI洞察 ========== */

/** 获取 AI 洞察 */
export async function fetchInsights() {
  const j = unwrap(await http.get('/api/ai/insights'));
  return asArray(j.insights || j);
}

/* ========== 客户激活 ========== */

/** 一键激活沉睡客户 */
export async function activateAllDormantCustomers() {
  const j = unwrap(await http.post('/api/ai/activate-all'));
  return j;
}

/** 激活单个客户 */
export async function activateCustomer(customerId) {
  // ✅ 使用唯一客户ID调用正确的单客户接口
  const j = unwrap(await http.post(`/api/ai/activate/${encodeURIComponent(customerId)}`));
  return j;
}

/** 分析客户行为 */
export async function analyzeCustomer(customerId) {
  const j = unwrap(await http.get(`/api/ai/customer/${customerId}/analysis`));
  return asObj(j.analysis || j);
}

/** 生成客户激活话术 */
export async function generateActivationMessage(customerId, channel = 'wechat') {
  const j = unwrap(await http.post('/api/ai/message/generate', {
    customerId,
    channel,
    purpose: 'activate'
  }));
  return asObj(j.message || j);
}

/* ========== AI预测 ========== */

/** 获取销售预测 */
export async function fetchSalesPrediction() {
  const j = unwrap(await http.get('/api/ai/sales-predict'));
  return asObj(j.prediction || j);
}

/** 客户分群分析 */
export async function customerSegmentation() {
  const j = unwrap(await http.get('/api/ai/segmentation'));
  return asObj(j.segments || j);
}
