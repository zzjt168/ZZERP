// ZZCoder 编程中心 API 客户端。
// 后端（web/src/server）挂在 /api/* 下，返回 { success, data }。
// 基址见 config/codeCenter.js：默认同域 /zzcoder-api（vite dev proxy / nginx 反代）。
// 这里刻意不用项目里的 axios 实例：编程中心可能指向另一台机器，不应该带 ERP 的 token、也不该弹全局错误。
import { getCoderApi, joinCoderApi } from '@/config/codeCenter';

export class CoderError extends Error {
  constructor(message, { status = 0, timeout = false, offline = false } = {}) {
    super(message);
    this.name = 'CoderError';
    this.status = status;
    this.timeout = timeout;
    this.offline = offline;
  }
}

async function request(path, { method = 'GET', body, timeout = 8000 } = {}) {
  const url = joinCoderApi(getCoderApi(), `/api${path}`);
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeout);
  try {
    const res = await fetch(url, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: ctrl.signal,
      credentials: 'omit',
    });
    const text = await res.text();
    let json = null;
    try { json = text ? JSON.parse(text) : null; } catch (_) { /* 非 JSON（nginx 404 页等） */ }
    if (!res.ok) {
      throw new CoderError((json && (json.message || json.error)) || `HTTP ${res.status}`, { status: res.status });
    }
    if (json && json.success === false) {
      throw new CoderError(json.message || json.error || '请求失败', { status: res.status });
    }
    return json && Object.prototype.hasOwnProperty.call(json, 'data') ? json.data : json;
  } catch (e) {
    if (e instanceof CoderError) throw e;
    if (e && e.name === 'AbortError') throw new CoderError('请求超时，后端没响应', { timeout: true });
    throw new CoderError('连不上 ZZCoder 后端，请检查服务是否启动 / 地址是否正确', { offline: true });
  } finally {
    clearTimeout(timer);
  }
}

/** 后端存活探测（服务端 /health 不在 /api 下，单独拼） */
export async function ping() {
  const url = joinCoderApi(getCoderApi(), '/health');
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 4000);
  try {
    const res = await fetch(url, { signal: ctrl.signal, credentials: 'omit' });
    if (!res.ok) return false;
    const json = await res.json();
    return !!(json && json.status === 'ok');
  } catch (_) {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

/* 会话 */
export const listSessions = () => request('/session/list');
export const connectSession = (nodeId, deviceId, deviceName) =>
  request('/session/connect', { method: 'POST', body: { nodeId, deviceId, deviceName } });
export const disconnectSession = (sessionId) =>
  request('/session/disconnect', { method: 'POST', body: { sessionId } });

/* 节点 */
export const listNodes = () => request('/node/list');
export const onlineNodes = () => request('/node/online');
export const registerNode = (info) => request('/node/register', { method: 'POST', body: info });
export const heartbeatNode = (nodeId) => request('/node/heartbeat', { method: 'POST', body: { nodeId } });

/* 任务 */
export const listTasks = (limit = 50) => request(`/task?limit=${Number(limit) || 50}`);
export const createTask = (task) => request('/task', { method: 'POST', body: task });
export const pauseTask = (taskId) => request(`/task/${taskId}/pause`, { method: 'POST' });
export const resumeTask = (taskId) => request(`/task/${taskId}/resume`, { method: 'POST' });
export const cancelTask = (taskId) => request(`/task/${taskId}/cancel`, { method: 'POST' });
export const taskLogs = (taskId) => request(`/task/${taskId}/logs`);
