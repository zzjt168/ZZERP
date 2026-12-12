import http from './http';
import { normalizeBoard, normalizePostMatrix, toOperatorPayload } from './adapters/operator';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.need = j && j.need;
    throw e;
  }
  return j;
}

export async function fetchOperatorBoard() {
  return normalizeBoard(unwrap(await http.get('/api/erp/operators')));
}

/** 新增 / 改档（账号为键 upsert；账号级 perms 后端按一层嵌套合并，不冲掉未展示的项） */
export async function saveOperator(form) {
  return unwrap(await http.post('/api/erp/operators', toOperatorPayload(form)));
}

export async function setOperatorEnabled(account, enabled) {
  return unwrap(await http.post('/api/erp/operators/enable', { account, enabled: !!enabled }));
}

export async function deleteOperator(account) {
  return unwrap(await http.post('/api/erp/operators/delete', { account }));
}

/** 返回含默认口令的结果（只用于当场告知管理员，别落日志） */
export async function resetOperatorPassword(account) {
  return unwrap(await http.post('/api/erp/operators/reset-password', { account }));
}

export async function fetchPostPerms(code) {
  return normalizePostMatrix(unwrap(await http.get(`/api/erp/posts/${encodeURIComponent(code)}/permissions`)));
}

export async function savePostPerms(code, held) {
  return unwrap(await http.post(`/api/erp/posts/${encodeURIComponent(code)}/permissions`, { held }));
}
