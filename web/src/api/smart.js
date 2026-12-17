import http from './http';
import { asArray, asObj } from '@/utils/safe';
import { smartBoard } from './adapters/smart';
import {
  normalizeAiDraft,
  normalizeApproval,
  normalizeOnboarding,
  normalizeReportFiles,
  normalizeTodoFeed,
  toApprovePayload,
  toAiCreatePayload,
  toReportPayload,
} from './adapters/smartOps';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.need = j && j.need;
    throw e;
  }
  return j;
}

/** 拉一块看板：optional 的接口失败当作空对象（页面照样画出可用的壳） */
export async function fetchBoard(key, tab = '') {
  const B = smartBoard(key);
  const reqs = typeof B.fetch === 'function' ? B.fetch(tab) : B.fetch;
  const data = {};
  await Promise.all(
    reqs.map(async (r) => {
      try {
        data[r.key] = unwrap(await http.get(r.url, { silent: !!r.optional }));
      } catch (e) {
        if (!r.optional) throw e;
        data[r.key] = {};
      }
    }),
  );
  return B.build(data, tab);
}

/* 待办 */
export async function fetchTodoFeed() {
  return normalizeTodoFeed(unwrap(await http.get('/api/todo/feed')));
}
export async function markNotificationRead(id) {
  await http.post('/api/todo/read', { id: Number(id) }, { silent: true });
}
export async function fetchApproval(id) {
  const j = unwrap(await http.get(`/api/approve/${id}`));
  return normalizeApproval(j.approval || j);
}
export async function decideApproval(id, approve, note = '') {
  unwrap(await http.post('/api/approve/decide', { id, approve: !!approve, note }));
}
export async function createApproval(form) {
  const j = unwrap(await http.post('/api/approve/create', toApprovePayload(form)));
  return normalizeApproval(j.approval);
}

/* 工作汇报 */
export async function fetchMyReports() {
  return normalizeReportFiles(unwrap(await http.get('/api/report/mine', { silent: true })));
}
export async function submitReport(form) {
  const j = unwrap(await http.post('/api/report/submit', toReportPayload(form)));
  return str(j.file);
}
const str = (v) => (v == null ? '' : String(v));

/* 新手入门 */
export async function fetchOnboarding() {
  return normalizeOnboarding(unwrap(await http.get('/api/erp/onboarding')));
}
export async function markOnboarding(taskKey, done) {
  unwrap(await http.post('/api/erp/onboarding/mark', { task_key: taskKey, done: !!done }));
}

/* AI 助手录单 */
export async function fetchAiExamples() {
  try {
    return asArray(unwrap(await http.get('/api/erp/ai-order/examples', { silent: true })).examples).map(str);
  } catch (_) {
    return [];
  }
}
export async function parseAiOrder(text, useLlm) {
  const j = unwrap(await http.post('/api/erp/ai-order/parse', { text, use_llm: !!useLlm }));
  return normalizeAiDraft({ ...j, source_text: text });
}
export async function createAiOrder(draft) {
  const j = unwrap(await http.post('/api/erp/ai-order/create', toAiCreatePayload(draft)));
  return asObj(j.doc);
}

/* 经营参谋：投喂 */
export async function feedAdvisor(text, title) {
  const j = unwrap(await http.post('/api/advisor/feed', { text, title, kind: 'wechat' }));
  return { parsed: Number(j.parsed_count) || 0 };
}

/* 检查管家婆状态 */
export async function checkGjpStatus() {
  const j = await http.get('/api/erp/gjp_status');
  return j || { ok: false, message: '状态检查失败', code: 'error' };
}

/* 吸收管家婆（只读管家婆、写泽众本地库；老板专用，耗时 1~5 分钟） */
export async function absorbGjp() {
  const j = await http.post('/api/erp/absorb', { full_cover: true, pagesize: 100, detail_limit: 80, limit: 800, refresh_states: true }, { timeout: 600000 });
  const d = j || {};
  if (d.ok === false) throw new Error(str(d.summary || d.error) || '同步失败');
  return str(d.summary) || '搞定';
}

/* AI 优化闭环三步走 */
export async function essenceFindData(params = {}) {
  const { user_query, top_k = 10 } = params;
  const query = new URLSearchParams({ user_query, top_k }).toString();
  const j = unwrap(await http.get(`/api/erp/essence/find_data?${query}`));
  return j;
}

export async function essenceFindDirection(params = {}) {
  const { user_query, data_samples = [] } = params;
  const j = unwrap(await http.post('/api/erp/essence/find_dir', { user_query, data_samples }));
  return j;
}

export async function essenceKill(issueId, action) {
  const j = unwrap(await http.post('/api/erp/essence/set_disposition', { issue_id: issueId, action }));
  return j;
}

export async function essenceGetPlan() {
  const j = unwrap(await http.get('/api/erp/essence/get_plan'));
  return j;
}

export async function essenceApprovePlan() {
  const j = unwrap(await http.post('/api/erp/essence/approve_plan'));
  return j;
}

export async function essenceRejectPlan() {
  const j = unwrap(await http.post('/api/erp/essence/reject_plan'));
  return j;
}

export async function essenceResolvePlan() {
  const j = unwrap(await http.post('/api/erp/essence/resolve_plan'));
  return j;
}

export async function essenceGetLoopStatus() {
  const j = unwrap(await http.get('/api/erp/essence/loop_status'));
  return j;
}

export async function essenceGetIssueEvidence(issueId) {
  const j = unwrap(await http.get(`/api/erp/essence/evidence?issue_id=${encodeURIComponent(issueId)}`));
  return j;
}

export async function essenceListIssues() {
  const j = unwrap(await http.get('/api/erp/essence/list_issues'));
  return j;
}

export async function essenceSyncState() {
  const j = unwrap(await http.get('/api/erp/essence/sync_state'));
  return j;
}

export async function essenceOplog() {
  const j = unwrap(await http.get('/api/erp/essence/oplog'));
  return j;
}

export async function essenceReset() {
  const j = unwrap(await http.post('/api/erp/essence/reset'));
  return j;
}
