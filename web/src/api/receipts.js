import http from './http';
import { asArray } from '@/utils/safe';
import { cashKind, normalizeReceipt, toReceiptPayload } from './adapters/receipt';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.needConfirm = j && j.need_confirm;
    e.code = j && j.code;
    throw e;
  }
  return j;
}

export async function fetchReceipt(id, kind = 'receipt') {
  const K = cashKind(kind);
  const j = unwrap(await http.get(`/api/erp/docs/${id}`));
  if (!j.doc || typeof j.doc !== 'object') throw new Error('单据不存在或已被删除');
  if (j.doc.doc_type && j.doc.doc_type !== K.type) throw new Error(`该单据不是${K.title}`);
  return normalizeReceipt(j.doc);
}

/** 新增或改草稿；返回保存后的收款单 */
export async function saveReceipt(form, kind = 'receipt') {
  const { path, body } = toReceiptPayload(form, kind);
  const j = unwrap(await http.post(path, body));
  return normalizeReceipt(j.doc);
}

/** 红冲：生成一张金额为负的对冲收款单，原单保留（后端 /api/erp/docs/red-storno） */
export async function redStornoReceipt(id) {
  return unwrap(await http.post('/api/erp/docs/red-storno', { id }));
}

/** 往来余额（客户应收 / 供应商应付，按名称），用来在新增收款时提示「该客户当前欠款」；取不到当没有 */
export async function fetchReceivable(name, partnerKind = 'customer') {
  try {
    const j = unwrap(await http.get('/api/erp/partner-balances', { params: { kind: partnerKind }, silent: true, silentLoading: true }));
    const hit = asArray(j.rows).find((r) => r && r.name === name);
    return hit ? Number(hit.balance) || 0 : 0;
  } catch (_) {
    return 0;
  }
}
