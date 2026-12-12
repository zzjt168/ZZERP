// 兼容性：后端字段缺失 / null / 异常类型 / 超长 / 极端值时，适配层不抛错且输出类型稳定。
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  normalizeProduct, buildCategoryTree, categoryQuery, listQuery, toBackendProduct, editState,
} from './product.js';
import {
  normalizeOrderRow, normalizeOrderDetail, normalizeLine, normalizePartner, normalizeProductHit,
  sortRows, paginate, summarize, validateOrder, toSavePayload, listParams, snapshot, orderStatusLabel,
} from './saleOrder.js';
import { calcTotals, calcLineAmount } from '../../utils/calc.js';
import { fmtMoney } from '../../utils/money.js';

const GARBAGE = [undefined, null, 0, 1, '', 'x', NaN, true, [], [1, 2], {}, () => 1, { id: {}, name: [], sku: 5 }];

test('normalizeProduct：任何输入都不抛，字段类型稳定', () => {
  for (const g of GARBAGE) {
    const p = normalizeProduct(g);
    for (const k of ['code', 'name', 'category', 'unit', 'barcode', 'note']) assert.equal(typeof p[k], 'string', k);
    for (const k of ['costPrice', 'salePrice', 'tradePrice', 'stock']) assert.ok(Number.isFinite(p[k]), k);
    assert.ok(Array.isArray(p.units) && Array.isArray(p.prices) && Array.isArray(p.warehouseStocks));
    assert.equal(p.source, 'own');
  }
});

test('normalizeProduct：脏子表 / 异常数值', () => {
  const p = normalizeProduct({
    sku: 123, name: 'n'.repeat(5000), cost: '1e999', price: '12abc', stock_qty: -5, gjp_id: 'abc', category_id: 'zz', is_stop: 'x',
    units: [null, 5, { unit_name: 'PCS', rate: 0 }, { unit_name: { a: 1 }, rate: 'x', is_base: '1' }], prices: 'oops', stocks: [{ warehouse: null, qty: 'n' }],
  });
  assert.equal(p.code, '123');
  assert.equal(p.name.length, 5000);
  assert.equal(p.costPrice, 0);
  assert.equal(p.salePrice, 0);
  assert.equal(p.stock, -5);
  assert.equal(p.source, 'own');
  assert.equal(p.categoryId, null);
  assert.equal(p.disabled, false);
  assert.deepEqual(p.units.map((u) => [u.name, u.rate, u.isBase]), [['PCS', 1, false], ['', 1, true]]);
  assert.deepEqual(p.prices, []);
  assert.deepEqual(p.warehouseStocks, [{ warehouse: '', qty: 0 }]);
});

test('buildCategoryTree：脏数据（自指/成环/缺 id/非数组）不爆栈不丢节点', () => {
  assert.deepEqual(buildCategoryTree(null), []);
  assert.deepEqual(buildCategoryTree('x'), []);
  const rows = [
    { id: 1, parent_id: 1, name: '自指' },
    { id: 2, parent_id: 3, name: '环A' },
    { id: 3, parent_id: 2, name: '环B' },
    { id: 4, parent_id: 999, name: '孤儿' },
    { id: 5, parent_id: 4, name: '孤儿子' },
    { name: '无id' },
    null,
    { id: 1, parent_id: 0, name: '重复id' },
    { id: 0, parent_id: 0, name: '未分类' },
  ];
  const t = buildCategoryTree(rows);
  const all = [];
  const walk = (ns) => ns.forEach((n) => (all.push(n.id), walk(n.children)));
  walk(t);
  assert.deepEqual(all.sort((a, b) => a - b), [0, 1, 2, 3, 4, 5]);
  assert.equal(t[t.length - 1].id, 0);
});

test('listQuery / categoryQuery：异常入参', () => {
  assert.deepEqual(listQuery({ page: 'x', pageSize: 0 }), { limit: 20, offset: 0 });
  assert.deepEqual(listQuery({ page: -3, pageSize: 10, q: 5 }), { limit: 10, offset: 0, q: '5' });
  assert.deepEqual(listQuery(), { limit: 20, offset: 0 });
  assert.deepEqual(categoryQuery({}), {});
  assert.deepEqual(categoryQuery({ id: 7 }), { category_id: 7 });
});

test('toBackendProduct / editState 容错', () => {
  assert.equal(toBackendProduct(null).unit, 'PCS');
  assert.equal(toBackendProduct({ code: { a: 1 }, name: undefined }).sku, '');
  assert.equal(editState(null, true).editable, true);
});

test('normalizeOrderRow：任何输入都不抛，金额数量恒为有限数', () => {
  for (const g of GARBAGE) {
    const r = normalizeOrderRow(g);
    for (const k of ['totalAmt', 'totalQty', 'paidAmt']) assert.ok(Number.isFinite(r[k]), k);
    for (const k of ['docNo', 'docDate', 'remark', 'partner', 'warehouse', 'salesperson', 'statusLabel']) assert.equal(typeof r[k], 'string', k);
  }
  const r = normalizeOrderRow({ id: 1, doc_no: 'X', partner_name: null, total_amt: 'NaN', total_qty: '1e400', paid_amt: undefined, deposit_amt: '88.5', status: { a: 1 }, remark: 12 });
  assert.equal(r.partner, '');
  assert.equal(r.totalAmt, 0);
  assert.equal(r.totalQty, 0);
  assert.equal(r.paidAmt, 88.5);
  assert.equal(r.statusLabel, '草稿');
});

test('normalizeOrderDetail：lines 缺失/非数组/脏行 → 至少一个空行', () => {
  for (const g of GARBAGE) {
    const o = normalizeOrderDetail(g);
    assert.ok(Array.isArray(o.lines) && o.lines.length >= 1);
    assert.equal(typeof o.partner, 'string');
    assert.ok(Array.isArray(o.childBillNos));
  }
  const o = normalizeOrderDetail({ id: 9, status: 'confirmed', lines: [null, 'x', { sku: 'A', qty: 'x', price: null, discount: 'abc', product_id: 'zz' }], child_bill_nos: 'x' });
  assert.equal(o.lines.length, 1);
  assert.equal(o.lines[0].qty, 0);
  assert.equal(o.lines[0].discount, 1);
  assert.equal(o.lines[0].productId, null);
  assert.deepEqual(o.childBillNos, []);
});

test('其余 normalize* 容错', () => {
  for (const g of GARBAGE) {
    normalizeLine(g);
    normalizePartner(g);
    assert.equal(typeof normalizeProductHit(g).price, 'number');
  }
});

test('sortRows / paginate / summarize 对非数组、脏行不抛', () => {
  assert.equal(sortRows(null, 'docNo', 'asc'), null);
  assert.deepEqual(paginate(null, 1, 10), []);
  assert.deepEqual(summarize(undefined), { count: 0, totalQty: 0, totalAmt: 0, paidAmt: 0 });
  const rows = [normalizeOrderRow({ doc_no: 'b' }), normalizeOrderRow(null), normalizeOrderRow({ doc_no: 'a', total_amt: 5 })];
  assert.deepEqual(sortRows(rows, 'docNo', 'asc').map((r) => r.docNo), ['', 'a', 'b']);
  assert.deepEqual(sortRows(rows, 'totalAmt', 'desc').map((r) => r.totalAmt), [5, 0, 0]);
});

test('空客户 / 0 价 / 超长名称 / 极端数量：校验与载荷', () => {
  const longName = '很长'.repeat(500);
  const line = (o) => ({ key: 'k', sku: 'A', name: longName, unit: 'PCS', qty: 1, price: 0, discount: 1, isGift: false, note: '', ...o });
  const v0 = validateOrder({ partner: null, lines: [line()] });
  assert.equal(v0.errors.partner, '请选择客户');
  // 0 价允许（后端会在审核时二次确认），数量 0 / 负数不允许
  assert.equal(validateOrder({ partner: 'P', lines: [line({ price: 0 })] }).ok, true);
  assert.equal(validateOrder({ partner: 'P', lines: [line({ qty: -1 })] }).ok, false);
  assert.equal(validateOrder({ partner: 'P', lines: [line({ qty: NaN })] }).ok, false);
  const p = toSavePayload({ id: 0, partner: 'P', lines: [line({ qty: 1e9, price: 1e6 })], warehouse: null, docDate: undefined, remark: null, salesperson: undefined });
  assert.equal(p.body.lines[0].amount, 1e15);
  assert.equal(p.body.lines[0].product_name.length, 1000);
  assert.equal(p.body.warehouse, '默认仓');
  assert.equal(typeof snapshot({ lines: null }), 'string');
});

test('金额工具对极端输入稳定', () => {
  assert.equal(fmtMoney(1e15), '1,000,000,000,000,000.00');
  assert.equal(fmtMoney(-0.004), '-0.00');
  assert.equal(calcLineAmount({ qty: 'x', price: 1 }), 0);
  assert.deepEqual(calcTotals([null, undefined, 5, { sku: 'A', qty: 1, price: 'x' }]), { count: 1, totalQty: 1, totalAmt: 0 });
});

test('listParams 异常入参', () => {
  assert.deepEqual(listParams({ range: 'x', partner: 5, q: null }), { type: 'so', limit: 2000, partner: '5' });
  assert.deepEqual(listParams({ partner: {}, q: [] }), { type: 'so', limit: 2000 });
});

test('状态：异常类型不抛', () => {
  assert.equal(orderStatusLabel({}, []), '草稿');
  assert.equal(orderStatusLabel(null, '已完成'), '已完成');
});
