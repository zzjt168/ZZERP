// 收款单（简化版）：后端字段 <-> 前端字段的纯函数适配层（无依赖，可 node --test）。
// 后端：`/api/erp/docs`（type=receipt）。收款类单据没有商品明细，只有 往来单位 + 金额 + 备注；
// 过账（审核）才动现金流：草稿可改可删；已过账不能改 / 删 / 弃审（后端只有订单支持弃审），更正走「红冲」（生成一张负数对冲单）。
import { cleanRemark, orderPhase, orderStatusLabel } from './saleOrder.js';
import { asObj, toNum as num, toStr as str } from '../../utils/safe.js';

export const RECEIPT_TYPE = 'receipt';
export const RECEIPT_WRITE_PERM = 'erp.finance.write';

export function blankReceipt({ user = '', today = '' } = {}) {
  return { id: 0, docNo: '', status: '', statusLabel: '', phase: 'draft', partner: '', docDate: today, amount: 0, remark: '', salesperson: user };
}

/** GET /api/erp/docs/{id} 的 doc → 表单对象 */
export function normalizeReceipt(raw) {
  const d = asObj(raw);
  const label = orderStatusLabel(d.status, d.gjp_state);
  return {
    id: d.id == null ? 0 : d.id,
    docNo: str(d.doc_no),
    status: str(d.status),
    statusLabel: label,
    phase: orderPhase(label),
    partner: str(d.partner_name),
    docDate: str(d.doc_date).slice(0, 10),
    amount: num(d.total_amt),
    remark: cleanRemark(d.remark),
    salesperson: str(d.salesperson) || str(d.created_by),
  };
}

/** 仅草稿可改（后端 update_draft_document 只认 draft）且有财务开单权限 */
export function receiptEditability(rec, canWrite) {
  if (rec.id && rec.phase !== 'draft') return { editable: false, reason: `「${rec.statusLabel}」收款单不能直接修改，如需更正请在列表里「红冲」` };
  if (!canWrite) return { editable: false, reason: '您的岗位无财务开单权限' };
  return { editable: true, reason: '' };
}

export function validateReceipt(form) {
  const errors = { partner: '', amount: '' };
  if (!str(form.partner).trim()) errors.partner = '请选择客户';
  if (!(num(form.amount) > 0)) errors.amount = '请填写大于 0 的收款金额';
  const messages = Object.values(errors).filter(Boolean);
  return { ok: messages.length === 0, errors, messages };
}

/**
 * 新单 → POST /api/erp/docs（type=receipt；后端按创建当天记业务日期）；
 * 草稿 → POST /api/erp/docs/update（可改往来 / 金额 / 备注 / 业务日期）。
 */
export function toReceiptPayload(form) {
  const common = { partner: str(form.partner).trim(), amount: num(form.amount), note: str(form.remark).trim() };
  if (form.id) return { path: '/api/erp/docs/update', body: { id: form.id, doc_date: str(form.docDate).slice(0, 10), ...common } };
  return { path: '/api/erp/docs', body: { type: RECEIPT_TYPE, salesperson: str(form.salesperson).trim(), ...common } };
}

export const snapshotReceipt = (f) => JSON.stringify([f.id, f.partner, f.docDate, num(f.amount), f.remark]);
