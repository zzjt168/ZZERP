// AI客户宝 API 客户端（文档 §8）。复用 http.js 的 X-Zezong-Token 鉴权与统一错误处理。
// 后端未接入 / 无数据时一律显示"待接入"，不填假数（文档 §3 / §9 红线）。
import http from './http';

const BASE = '/api/erp/ai-customer';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.need = j && j.need;
    throw e;
  }
  return j;
}

// ---------- 读 ----------
export async function fetchOverview() {
  return unwrap(await http.get(`${BASE}/overview`, { silent: true }));
}

export async function fetchDormant(params = {}) {
  return unwrap(await http.get(`${BASE}/dormant`, { params, silent: true }));
}

export async function fetchCustomers(params = {}) {
  return unwrap(await http.get(`${BASE}/customers`, { params, silent: true }));
}

export async function fetchTasks(params = {}) {
  return unwrap(await http.get(`${BASE}/tasks`, { params, silent: true }));
}

export async function fetchOpportunities(params = {}) {
  return unwrap(await http.get(`${BASE}/opportunities`, { params, silent: true }));
}

export async function fetchProfit(params = {}) {
  return unwrap(await http.get(`${BASE}/profit`, { params, silent: true }));
}

// ---------- 写（均需 approve_by，由后端强制校验；前端从登录态带出）----------
function withApprove(body, user) {
  return { ...body, approve_by: body.approve_by || user || '' };
}

export async function syncEvent(body, user) {
  return unwrap(await http.post(`${BASE}/sync`, withApprove(body, user)));
}

export async function bindContact(body, user) {
  return unwrap(await http.post(`${BASE}/bind`, withApprove(body, user)));
}

export async function gradeCustomer(body, user) {
  return unwrap(await http.post(`${BASE}/grade`, withApprove(body, user)));
}

export async function createPlan(body, user) {
  return unwrap(await http.post(`${BASE}/plan`, withApprove(body, user)));
}

export async function approveTouch(body, user) {
  return unwrap(await http.post(`${BASE}/approve`, withApprove(body, user)));
}

export async function addFeedback(body, user) {
  return unwrap(await http.post(`${BASE}/feedback`, withApprove(body, user)));
}
