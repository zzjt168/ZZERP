import http from './http';
import { asArray } from '@/utils/safe';
import { normalizeReadDetail, normalizeReadRow, readKind, readParams } from './adapters/docRead';
import { stripTag } from './adapters/saleOrder';

function unwrap(j) {
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return j;
}

export async function fetchReadDocs(kind, filters) {
  const K = readKind(kind);
  const params = readParams({ ...filters, type: K.type, ...(K.forceStatus ? { status: K.forceStatus } : {}) });
  const j = unwrap(await http.get('/api/erp/docs', { params }));
  const all = asArray(j.rows).map(normalizeReadRow);
  const tag = K.tag || '';
  const rows = tag ? all.filter((r) => String(r.remark).includes(tag)).map((r) => ({ ...r, remark: stripTag(r.remark, tag) })) : all;
  return { rows, truncated: all.length >= params.limit };
}

export async function fetchReadDoc(id, kind) {
  const K = readKind(kind);
  const j = unwrap(await http.get(`/api/erp/docs/${id}`));
  if (!j.doc || typeof j.doc !== 'object') throw new Error('单据不存在或已被删除');
  if (K.type && j.doc.doc_type && j.doc.doc_type !== K.type) throw new Error(`该单据不是${K.title}`);
  return normalizeReadDetail(j.doc);
}
