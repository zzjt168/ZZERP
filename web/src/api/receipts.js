import http from './http';
import { asArray } from '@/utils/safe';
import { RECEIPT_TYPE, normalizeReceipt, toReceiptPayload } from './adapters/receipt';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.needConfirm = j && j.need_confirm;
    e.code = j && j.code;
    throw e;
  }
  return j;
}

export async function fetchReceipt(id) {
  const j = unwrap(await http.get(`/api/erp/docs/${id}`));
  if (!j.doc || typeof j.doc !== 'object') throw new Error('单据不存在或已被删除');
  if (j.doc.doc_type && j.doc.doc_type !== RECEIPT_TYPE) throw new Error('该单据不是收款单');
  return normalizeReceipt(j.doc);
}

/** 新增或改草稿；返回保存后的收款单 */
export async function saveReceipt(form) {
  const { path, body } = toReceiptPayload(form);
  const j = unwrap(await http.post(path, body));
  return normalizeReceipt(j.doc);
}

/** 红冲：生成一张金额为负的对冲收款单，原单保留（后端 /api/erp/docs/red-storno） */
export async function redStornoReceipt(id) {
  return unwrap(await http.post('/api/erp/docs/red-storno', { id }));
}

/** 客户应收余额（按名称），用来在新增收款时提示「该客户当前欠款」；取不到当没有 */
export async function fetchReceivable(name) {
  try {
    const j = unwrap(await http.get('/api/erp/partner-balances', { params: { kind: 'customer' }, silent: true, silentLoading: true }));
    const hit = asArray(j.rows).find((r) => r && r.name === name);
    return hit ? Number(hit.balance) || 0 : 0;
  } catch (_) {
    return 0;
  }
}
