import test from 'node:test';
import assert from 'node:assert/strict';
import { CASH_KINDS, blankReceipt, canStornoRow, canVoidRow, cashKind, toReceiptExtra, normalizeReceipt, receiptEditability, snapshotReceipt, toReceiptPayload, validateReceipt } from './receipt.js';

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
  assert.deepEqual(Object.keys(CASH_KINDS), ['receipt', 'payment', 'other_expense', 'other_income', 'acct_adjust', 'voucher', 'transfer']);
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

test('其他费用单 / 其他收入单 / 账户转款单：往来方模式、必填项、补写字段', () => {
  const ks = Object.values(CASH_KINDS);
  for (const k of ['listPath', 'routeName', 'menuId', 'tableKey']) assert.equal(new Set(ks.map((x) => x[k])).size, 7, k);
  assert.equal(cashKind('other_expense').partnerMode, 'text');
  assert.equal(cashKind('transfer').partnerMode, 'none');
  assert.equal(cashKind('receipt').partnerMode, 'select');

  const base = { ...blankReceipt({ user: '陈犇', today: '2026-12-12' }), amount: 50 };
  // 费用 / 收入：往来方选填，只要金额 > 0
  assert.equal(validateReceipt(base, 'other_expense').ok, true);
  assert.equal(validateReceipt({ ...base, amount: 0 }, 'other_income').errors.amount, '请填写大于 0 的收入金额');
  // 收款 / 付款：往来方仍必选
  assert.equal(validateReceipt(base, 'receipt').errors.partner, '请选择客户');
  // 转款：转出 / 转入必填且不能相同
  assert.equal(validateReceipt(base, 'transfer').errors.accountFrom, '请选择转出账户');
  assert.equal(validateReceipt({ ...base, accountFrom: '现金' }, 'transfer').errors.accountTo, '请选择转入账户');
  assert.equal(validateReceipt({ ...base, accountFrom: '现金', accountTo: '现金' }, 'transfer').errors.accountTo, '转入账户不能和转出账户相同');
  assert.equal(validateReceipt({ ...base, accountFrom: '现金', accountTo: '工商银行' }, 'transfer').ok, true);

  // 后端建单接口不收账户字段 → 保存时补写：往来（非选择模式）/ settle_account / warehouse(+_to)
  assert.deepEqual(toReceiptExtra({ ...base, partner: ' 运输公司 ', account: ' 现金 ' }, 'other_expense'), { partner: '运输公司', settle_account: '现金' });
  assert.deepEqual(toReceiptExtra({ ...base, accountFrom: ' 现金 ', accountTo: '工商银行' }, 'transfer'), { partner: '', warehouse: '现金', warehouse_to: '工商银行' });
  assert.deepEqual(toReceiptExtra({ ...base, partner: '甲', account: '微信支付' }, 'receipt'), { settle_account: '微信支付' });
  assert.deepEqual(toReceiptPayload({ ...base, partner: '', remark: '运费' }, 'other_expense'), {
    path: '/api/erp/docs',
    body: { type: 'other_expense', salesperson: '陈犇', partner: '', amount: 50, note: '运费' },
  });

  // 详情 → 表单：账户字段
  const r = normalizeReceipt({ id: 5, status: 'draft', total_amt: 80, warehouse: '现金', warehouse_to: '工商银行', settle_account: '招商银行' });
  assert.equal(r.accountFrom, '现金');
  assert.equal(r.accountTo, '工商银行');
  assert.equal(r.account, '招商银行');
  assert.notEqual(snapshotReceipt(r), snapshotReceipt({ ...r, account: '微信支付' }));
});

test('第十批：账户调整单（金额可负）/ 会计凭证（只能作废）并入资金类单据', () => {
  const A = cashKind('acct_adjust');
  assert.equal(A.signedAmount, true);
  assert.equal(A.partnerMode, 'none');
  assert.equal(A.listPath, '/finance/acct-adjust');
  const base = { ...blankReceipt({ user: '陈犇', today: '2026-12-12' }), amount: -10 };
  assert.equal(validateReceipt(base, 'acct_adjust').ok, true);
  assert.equal(validateReceipt({ ...base, amount: 25 }, 'acct_adjust').ok, true);
  assert.match(validateReceipt({ ...base, amount: 0 }, 'acct_adjust').errors.amount, /不能为 0/);
  assert.equal(validateReceipt({ ...base, amount: -10 }, 'receipt').errors.amount.length > 0, true);
  assert.equal(toReceiptPayload({ ...base, partner: '' }, 'acct_adjust').body.amount, -10);
  assert.deepEqual(toReceiptExtra({ ...base, account: '现金' }, 'acct_adjust'), { partner: '', settle_account: '现金' });

  const V = cashKind('voucher');
  assert.equal(V.undo, 'void');
  assert.equal(V.signedAmount, false);
  const posted = (o) => ({ phase: 'posted', totalAmt: 5, remark: '', ...o });
  assert.equal(canStornoRow(cashKind('receipt'), posted()), true);
  assert.equal(canStornoRow(cashKind('receipt'), posted({ totalAmt: -5 })), false);
  assert.equal(canStornoRow(A, posted({ totalAmt: 5 })), true, '正数调整单可以红冲');
  assert.equal(canStornoRow(A, posted({ totalAmt: -5 })), true, '负数调整单也可以红冲（后端第十一批已修：符号取反）');
  assert.equal(canStornoRow(A, posted({ totalAmt: -5, remark: '红冲原单：ZHTZ1' })), false, '红冲单本身不能再红冲');
  assert.equal(canStornoRow(A, posted({ totalAmt: 5, remark: '红冲原单：ZHTZ1' })), false, '负数调整单的红冲单是正数，同样不能再红冲');
  assert.equal(canStornoRow(A, posted({ remark: '[已红冲 → ZHTZ2]' })), false, '已红冲过的不能重复红冲');
  assert.equal(canStornoRow(V, posted()), false);
  assert.equal(canVoidRow(V, posted()), true);
  assert.equal(canVoidRow(V, posted({ phase: 'draft' })), false);
  assert.equal(canVoidRow(cashKind('receipt'), posted()), false);
});
