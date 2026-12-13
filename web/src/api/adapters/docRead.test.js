import test from 'node:test';
import assert from 'node:assert/strict';
import { DOC_SHORT, HISTORY_CATS, READ_KINDS, docInCat, docOpenPath, normalizeReadDetail, normalizeReadRow, readKind, readParams, summarizeRead } from './docRead.js';

// 夹具字段取自 documents / document_lines 表
const row = {
  id: 7, doc_type: 'stock_transfer', doc_no: 'YCD2612120001', doc_date: '2026-12-12 10:00:00', status: 'confirmed', gjp_state: '',
  warehouse: '默认仓', warehouse_to: '二仓', total_qty: 30, total_amt: 12.5, created_by: '陈犇', remark: '补货\n[改单 by 陈犇 2026-12-12 09:00:00]', product_hint: 'T-0001 端子',
};

test('READ_KINDS：五种库存业务单据 + 拆装单 / 分量盘点单 + 经营历程，路径 / 路由名 / 表格 key 不重复，移仓有调入仓库，盘点有账面列', () => {
  const kinds = Object.values(READ_KINDS);
  assert.equal(kinds.length, 9);
  assert.equal(new Set(kinds.map((k) => k.listPath)).size, 9);
  assert.equal(new Set(kinds.map((k) => k.routeName)).size, 9);
  assert.equal(new Set(kinds.map((k) => k.tableKey)).size, 9);
  assert.equal(READ_KINDS.asm_doc.tag, '[拆装]');
  assert.equal(READ_KINDS.asm_doc.type, 'stock_adjust');
  assert.equal(READ_KINDS.batch_check.tag, '[分量盘点]');
  assert.equal(READ_KINDS.batch_check.type, 'stock_check');
  assert.equal(READ_KINDS.stock_transfer.hasTo, true);
  assert.equal(READ_KINDS.stock_check.lineExtra, true);
  assert.equal(readKind('nope').type, 'stock_transfer');
  assert.deepEqual(readKind('other_in').statusOptions.map((o) => o.value), ['draft', 'posted', 'red']);
});

test('normalizeReadRow：状态阶段 / 调入仓库 / 备注剔除改单痕迹', () => {
  const r = normalizeReadRow(row);
  assert.equal(r.docDate, '2026-12-12');
  assert.equal(r.statusLabel, '已过账');
  assert.equal(r.phase, 'posted');
  assert.equal(r.warehouseTo, '二仓');
  assert.equal(r.remark, '补货');
  assert.equal(r.totalQty, 30);
  assert.equal(normalizeReadRow(null).id, null);
  assert.equal(normalizeReadRow({ ...row, status: 'draft' }).phase, 'draft');
});

test('normalizeReadDetail：明细含账面 / 盈亏', () => {
  const d = normalizeReadDetail({
    ...row,
    type_label: '盘点单',
    lines: [{ id: 1, sku: 'T-0001', product_name: '端子', unit: 'PCS', qty: 98, book_qty: 100, price: 0.5, amount: 49 }, null, { id: 2, sku: 'X', qty: 5 }],
  });
  assert.equal(d.lines.length, 2);
  assert.equal(d.lines[0].diff, -2);
  assert.equal(d.lines[0].bookQty, 100);
  assert.equal(d.lines[1].name, '');
  assert.equal(d.typeLabel, '盘点单');
});

test('readParams / summarizeRead', () => {
  assert.deepEqual(readParams({ type: 'stock_check', range: ['2026-12-01', '2026-12-12'], status: 'red', q: ' x ' }), {
    type: 'stock_check', limit: 2000, d0: '2026-12-01', d1: '2026-12-12', status: 'red', q: 'x',
  });
  assert.deepEqual(readParams({ type: 'other_in' }), { type: 'other_in', limit: 2000 });
  assert.deepEqual(summarizeRead([{ totalQty: 1.5, totalAmt: 2 }, { totalQty: 2, totalAmt: 0.5 }]), { count: 2, totalQty: 3.5, totalAmt: 2.5 });
});

test('经营历程：全部类型混排（不带 type 参数），类别筛选 + 点行去对应页面', () => {
  const H = READ_KINDS.history;
  assert.equal(H.allTypes, true);
  assert.equal(H.type, '');
  assert.equal(H.listPath, '/history');
  assert.deepEqual(readParams({ type: H.type, range: ['2026-12-01', '2026-12-12'] }), { limit: 2000, d0: '2026-12-01', d1: '2026-12-12' });
  const r = normalizeReadRow({ id: 9, doc_type: 'outbound', type_label: '销售单（出库单）', doc_no: 'XSD1', status: 'confirmed' });
  assert.equal(r.docType, 'outbound');
  assert.equal(r.typeLabel, '销售单');
  assert.equal(normalizeReadRow({ doc_type: 'zzz', type_label: '奇怪单' }).typeLabel, '奇怪单');
  assert.equal(HISTORY_CATS.length, 5);
  assert.equal(docInCat('so', 'order'), true);
  assert.equal(docInCat('outbound', 'order'), false);
  assert.equal(docInCat('receipt', 'cash'), true);
  assert.equal(docInCat('stock_transfer', 'stock'), true);
  assert.equal(docInCat('anything', ''), true);
  // 每种后端单据类型至少属于一个类别（opening_* 期初单除外）
  for (const t of Object.keys(DOC_SHORT).filter((x) => !x.startsWith('opening_'))) assert.ok(HISTORY_CATS.some((c) => c.types.includes(t)), `${t} 没有类别`);
  assert.equal(docOpenPath('so', 7), '/sales/orders/7');
  assert.equal(docOpenPath('inbound', 8), '/purchase/inbound/8');
  assert.equal(docOpenPath('stock_transfer', 9), '/stock/transfer/9');
  assert.equal(docOpenPath('receipt', 1), '/receipts');
  assert.equal(docOpenPath('other_expense', 1), '/finance/other-expense');
  assert.equal(docOpenPath('other_in', 1), '/stock/other-in/1');
  assert.equal(docOpenPath('stock_adjust', 3), '/stock/adjust/3');
  assert.equal(docOpenPath('stock_check', 3), '/stock/check/3');
  assert.equal(docOpenPath('voucher', 1), '/finance/voucher');
  assert.equal(docOpenPath('writeoff', 1), '');
});
