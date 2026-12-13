import http from './http';
import { asArray } from '@/utils/safe';
import { normalizeAdjustDoc, normalizeAdjustProduct, toAdjustPayload } from './adapters/adjust';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.need = j && j.need;
    throw e;
  }
  return j;
}

export async function fetchAdjusts(kind, { status = '', q = '' } = {}) {
  const j = unwrap(await http.get('/api/erp/adjust-docs', { params: { kind, status, q, limit: 1000 } }));
  return asArray(j.rows).map(normalizeAdjustDoc);
}

export async function fetchAdjust(id) {
  return normalizeAdjustDoc(unwrap(await http.get(`/api/erp/adjust-docs/${id}`)).doc);
}

export async function saveAdjust(kind, form) {
  return normalizeAdjustDoc(unwrap(await http.post('/api/erp/adjust-docs', toAdjustPayload(kind, form))).doc);
}

const act = async (kind, action, id) => normalizeAdjustDoc(unwrap(await http.post(`/api/erp/adjust-docs/${action}`, { kind, id })).doc);
export const confirmAdjust = (kind, id) => act(kind, 'confirm', id);
export const revertAdjust = (kind, id) => act(kind, 'revert', id);

export async function deleteAdjust(kind, id) {
  unwrap(await http.post('/api/erp/adjust-docs/delete', { kind, id }));
}

export async function searchAdjustProducts(q = '') {
  const j = unwrap(await http.get('/api/erp/products', { params: { q, limit: 20, offset: 0 }, silentLoading: true }));
  return asArray(j.rows).map(normalizeAdjustProduct);
}
