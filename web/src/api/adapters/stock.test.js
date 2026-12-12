import test from 'node:test';
import assert from 'node:assert/strict';
import { filterStock, normalizeStockRow, summarizeStock } from './stock.js';

// 夹具字段取自 ErpStore.inventory_rows() 的真实输出
const raw = [
  { product_id: 1, sku: 'T-0001', name: '端子 2.54mm 公头', unit: 'PCS', warehouse: '默认仓', stock_qty: 2000, qty: 2000, cost: 0.3, avg_cost: 0.32, price: 0.5, reserved_qty: 500, available_qty: 1500 },
  { product_id: 3, sku: 'H-0003', name: '胶壳 4P 白色', unit: 'PCS', warehouse: '二仓', stock_qty: -30, qty: -30, cost: 1, avg_cost: 0, price: 1.2, reserved_qty: 0, available_qty: -30 },
  { product_id: 4, sku: 'W-0004', name: '线材 1.0mm', unit: 'M', warehouse: '默认仓', stock_qty: 0, qty: 0, cost: 2, price: 3, reserved_qty: 40, available_qty: -40 },
];
const rows = raw.map(normalizeStockRow);

test('normalizeStockRow：加权成本优先，没有就回落档案成本；金额 = 数量 × 成本', () => {
  assert.equal(rows[0].cost, 0.32);
  assert.equal(rows[0].value, 640);
  assert.equal(rows[1].cost, 1);
  assert.equal(rows[1].value, -30);
  assert.equal(rows[0].key, '1|默认仓');
  assert.equal(rows[2].available, -40);
});

test('normalizeStockRow：缺字段不崩，可用 = 实际 − 占用', () => {
  const r = normalizeStockRow({ sku: 'X', stock_qty: 10, reserved_qty: 3 });
  assert.equal(r.available, 7);
  assert.equal(r.warehouse, '默认仓');
  assert.equal(normalizeStockRow(null).qty, 0);
});

test('filterStock：关键字 / 状态 / 仓库', () => {
  assert.equal(filterStock(rows).length, 3);
  assert.deepEqual(filterStock(rows, { q: '胶壳' }).map((r) => r.sku), ['H-0003']);
  assert.deepEqual(filterStock(rows, { q: '二仓' }).map((r) => r.sku), ['H-0003']);
  assert.deepEqual(filterStock(rows, { state: 'neg' }).map((r) => r.sku), ['H-0003']);
  assert.deepEqual(filterStock(rows, { state: 'reserved' }).map((r) => r.sku), ['T-0001', 'W-0004']);
  assert.deepEqual(filterStock(rows, { state: 'short' }).map((r) => r.sku), ['H-0003', 'W-0004']);
  assert.deepEqual(filterStock(rows, { warehouses: ['默认仓'] }).map((r) => r.sku), ['T-0001', 'W-0004']);
  assert.deepEqual(filterStock(rows, { q: 'pcs t-', warehouses: ['默认仓'] }), []);
});

test('summarizeStock', () => {
  assert.deepEqual(summarizeStock(rows), { count: 3, skus: 3, qty: 1970, reserved: 540, value: 610 });
  assert.deepEqual(summarizeStock([]), { count: 0, skus: 0, qty: 0, reserved: 0, value: 0 });
});
