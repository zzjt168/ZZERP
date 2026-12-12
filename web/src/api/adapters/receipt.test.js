import test from 'node:test';
import assert from 'node:assert/strict';
import { CASH_KINDS, blankReceipt, cashKind, normalizeReceipt, receiptEditability, snapshotReceipt, toReceiptPayload, validateReceipt } from './receipt.js';

const doc = {
  id: 9, doc_type: 'receipt', doc_no: 'SKD2612120001', doc_date: '2026-12-12', partner_name: '深圳市宏达电子有限公司',
  status: 'draft', gjp_state: null, total_amt: 1600, remark: '货款\n[改单 by 陈犇 2026-12-12 09:00:00]', created_by: '陈犇', salesperson: '',
};

test('normalizeReceipt：状态阶段 / 金额 / 剔除改单痕迹 / 经手人回落创建人', () => {
  const r = normalizeReceipt(doc);
  assert.equal(r.phase, 'draft');
  assert.equal(r.statusLabel, '草稿');
  assert.equal(r.amount, 1600);
  assert.equal(r.remark, '货款');
  assert.equal(r.salesperson, '陈犇');
  assert.equal(normalizeReceipt({ ...doc, status: 'confirmed', gjp_state: '已过账' }).phase, 'posted');
  assert.equal(normalizeReceipt(null).id, 0);
});

test('receiptEditability：只有草稿且有权限才能改', () => {
  assert.deepEqual(receiptEditability(normalizeReceipt(doc), true), { editable: true, reason: '' });
  assert.equal(receiptEditability(normalizeReceipt(doc), false).editable, false);
  const posted = normalizeReceipt({ ...doc, status: 'confirmed', gjp_state: '已过账' });
  assert.match(receiptEditability(posted, true).reason, /已过账.*红冲/);
  assert.equal(receiptEditability(blankReceipt(), true).editable, true);
});

test('validateReceipt：客户必选、金额必须 > 0', () => {
  const f = blankReceipt({ user: '陈犇', today: '2026-12-12' });
  assert.equal(validateReceipt(f).ok, false);
  assert.equal(validateReceipt({ ...f, partner: '甲', amount: 0 }).errors.amount, '请填写大于 0 的收款金额');
  assert.equal(validateReceipt({ ...f, partner: '甲', amount: -5 }).ok, false);
  assert.equal(validateReceipt({ ...f, partner: ' ', amount: 5 }).errors.partner, '请选择客户');
  assert.equal(validateReceipt({ ...f, partner: '甲', amount: 5.5 }).ok, true);
});

test('toReceiptPayload：新单 POST /docs（type=receipt，金额走 amount）；草稿 POST /docs/update', () => {
  const f = { ...blankReceipt({ user: '陈犇', today: '2026-12-12' }), partner: ' 甲 ', amount: 100, remark: ' 现金 ' };
  assert.deepEqual(toReceiptPayload(f), {
    path: '/api/erp/docs',
    body: { type: 'receipt', salesperson: '陈犇', partner: '甲', amount: 100, note: '现金' },
  });
  assert.deepEqual(toReceiptPayload({ ...f, id: 9 }), {
    path: '/api/erp/docs/update',
    body: { id: 9, doc_date: '2026-12-12', partner: '甲', amount: 100, note: '现金' },
  });
});

test('snapshotReceipt：金额 / 往来 / 备注变化才算脏', () => {
  const a = { ...blankReceipt(), partner: '甲', amount: 1 };
  assert.equal(snapshotReceipt(a), snapshotReceipt({ ...a }));
  assert.notEqual(snapshotReceipt(a), snapshotReceipt({ ...a, amount: 2 }));
});

test('付款单：同一套适配，往来方是供应商，type=payment', () => {
  const K = cashKind('payment');
  assert.equal(K.type, 'payment');
  assert.equal(K.partnerKind, 'supplier');
  assert.equal(K.listPath, '/payments');
  assert.equal(cashKind('nope').type, 'receipt');
  assert.deepEqual(Object.keys(CASH_KINDS), ['receipt', 'payment']);
  const f = { ...blankReceipt({ user: '陈犇', today: '2026-12-12' }), partner: '东莞胶壳厂', amount: 80, remark: '货款' };
  assert.deepEqual(toReceiptPayload(f, 'payment'), {
    path: '/api/erp/docs',
    body: { type: 'payment', salesperson: '陈犇', partner: '东莞胶壳厂', amount: 80, note: '货款' },
  });
  assert.equal(validateReceipt({ ...f, partner: '' }, 'payment').errors.partner, '请选择供应商');
  assert.equal(validateReceipt({ ...f, amount: 0 }, 'payment').errors.amount, '请填写大于 0 的付款金额');
  const posted = normalizeReceipt({ id: 3, status: 'confirmed', gjp_state: '已过账', total_amt: 80 });
  assert.match(receiptEditability(posted, true, 'payment').reason, /付款单不能直接修改.*红冲/);
});
