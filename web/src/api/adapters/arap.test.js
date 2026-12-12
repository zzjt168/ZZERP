import test from 'node:test';
import assert from 'node:assert/strict';
import {
  RECON_KINDS,
  buildStatement,
  filterBalances,
  mergeOverdue,
  normalizeAgingRow,
  normalizeBalanceRow,
  normalizeOverdueBill,
  overdueDays,
  reconKind,
  statementParams,
  summarizeBalances,
  summarizeOverdue,
} from './arap.js';

// 夹具字段取自 partner_balances / partner_aging / overdue_bill_rows 的真实输出
const bal = [
  { partner_id: 1, name: '深圳市宏达电子有限公司', contact: '王经理', phone: '13800000001', debit: 1600, credit: 200, balance: 1400 },
  { partner_id: 2, name: '东莞市联创五金厂', contact: '李工', phone: '', debit: 0, credit: 50, balance: -50 },
  { partner_id: null, name: '无档案客户', debit: 10, credit: 10, balance: 0 },
].map(normalizeBalanceRow);

test('RECON_KINDS：借贷口径与后端 partner_balances 一致', () => {
  assert.deepEqual(RECON_KINDS.customer.debitTypes, ['outbound', 'opening_ar']);
  assert.deepEqual(RECON_KINDS.customer.creditTypes, ['sales_return', 'receipt']);
  assert.deepEqual(RECON_KINDS.supplier.debitTypes, ['inbound', 'opening_ap']);
  assert.deepEqual(RECON_KINDS.supplier.creditTypes, ['purchase_return', 'payment']);
  assert.equal(reconKind('nope').kind, 'customer');
  assert.equal(RECON_KINDS.supplier.balanceLabel, '应付余额');
});

test('normalizeBalanceRow / filterBalances / summarizeBalances', () => {
  assert.equal(bal[2].id, '无档案客户', '无 partner_id 回落用名称做行键');
  assert.deepEqual(filterBalances(bal, { state: 'owe' }).map((r) => r.id), [1]);
  assert.deepEqual(filterBalances(bal, { state: 'prepaid' }).map((r) => r.id), [2]);
  assert.deepEqual(filterBalances(bal, { q: '联创 13' }).length, 0);
  assert.deepEqual(filterBalances(bal, { q: '王经理' }).map((r) => r.id), [1]);
  assert.deepEqual(summarizeBalances(bal), { count: 3, debit: 1610, credit: 260, owe: 1400, balance: 1350 });
  assert.equal(normalizeBalanceRow(null).balance, 0);
});

test('statementParams：多类型 + 只取已过账', () => {
  assert.deepEqual(statementParams('customer'), { type: 'outbound,opening_ar,sales_return,receipt', status: 'confirmed', limit: 2000 });
  assert.equal(statementParams('supplier').type, 'inbound,opening_ap,purchase_return,payment');
});

test('buildStatement：借 + 贷 −，按日期累计，名称精确匹配，红字单为负数', () => {
  const docs = [
    { id: 3, doc_type: 'receipt', doc_no: 'SKD3', doc_date: '2026-12-11 09:00:00', partner_name: '甲', total_amt: 300, gjp_state: '' },
    { id: 1, doc_type: 'outbound', doc_no: 'XSD1', doc_date: '2026-12-10', partner_name: '甲', total_amt: 1000, gjp_state: '已红冲' },
    { id: 2, doc_type: 'outbound', doc_no: 'XSD2', doc_date: '2026-12-10', partner_name: '甲', total_amt: -1000, gjp_state: '红冲单', remark: '红冲原单：XSD1' },
    { id: 4, doc_type: 'sales_return', doc_no: 'XSTH4', doc_date: '2026-12-12', partner_name: '甲', total_amt: 100 },
    { id: 5, doc_type: 'outbound', doc_no: 'X5', doc_date: '2026-12-12', partner_name: '甲二厂', total_amt: 999 },
    null,
  ];
  const s = buildStatement(docs, 'customer', '甲');
  assert.deepEqual(s.rows.map((r) => r.docNo), ['XSD1', 'XSD2', 'SKD3', 'XSTH4']);
  assert.deepEqual(s.rows.map((r) => r.balance), [1000, 0, -300, -400]);
  assert.equal(s.balance, -400);
  assert.equal(s.rows[0].typeLabel, '销售单');
  assert.equal(s.rows[1].credit, 0);
  assert.equal(s.rows[1].debit, -1000);
  assert.equal(s.rows[2].credit, 300);
  assert.equal(s.rows[0].stateLabel, '已红冲');
  assert.deepEqual(buildStatement([], 'supplier', '乙'), { rows: [], balance: 0 });
});

test('超期：normalizeAgingRow / normalizeOverdueBill / mergeOverdue / summarizeOverdue / overdueDays', () => {
  const a = normalizeAgingRow({ name: '宏达', contact: '王', balance: 1400, last_bill_date: '2026-10-01', age_days: 72, bucket: '60-90天', overdue: 1 }, 'customer');
  assert.equal(a.side, '应收');
  assert.equal(a.age, 72);
  assert.equal(a.overdue, true);
  const b = normalizeOverdueBill({ doc_type: 'inbound', doc_type_name: '进货单', doc_no: 'JHD1', partner_name: '胶壳厂', doc_date: '2026-09-01', total_amt: 500, due_date: '2026-10-01', unsettled_amt: 300, age_days: 103, created_by: '陈' }, 'supplier');
  assert.equal(b.side, '应付');
  assert.equal(b.unsettled, 300);
  assert.equal(b.typeLabel, '进货单');
  const merged = mergeOverdue([[a], [b]]);
  assert.deepEqual(merged.map((r) => r.age), [103, 72]);
  assert.deepEqual(summarizeOverdue(merged), { count: 2, recv: 1400, pay: 300 });
  assert.equal(overdueDays(''), 30);
  assert.equal(overdueDays('90'), 90);
  assert.equal(overdueDays('x'), 30);
});
