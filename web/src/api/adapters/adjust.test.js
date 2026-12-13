import test from 'node:test';
import assert from 'node:assert/strict';
import {
  ADJUST_KINDS, adjustToForm, blankAdjustLine, estimateDelta, filterAdjusts, normalizeAdjustDoc, stockPickOptions, summarizeAdjusts, toAdjustPayload, validateAdjust,
} from './adjust.js';

const RAW = {
  id: 7, kind: 'price', doc_no: 'TJD2612130001', doc_date: '2026-12-13', status: 'confirmed', remark: '春季', created_by: '甲', confirmed_by: '乙',
  lines: [{ id: 1, sku: 'A', product_name: '商品A', unit: 'PCS', old_price: 2, old_trade: 0, old_cost: 1, new_price: 3, new_trade: null, new_cost: null, qty: 0, delta_amt: 0 }],
};

test('normalizeAdjustDoc：状态文案 / 空价格保持 null（= 不改）/ 脏数据不崩', () => {
  const d = normalizeAdjustDoc(RAW);
  assert.equal(d.statusLabel, '已确认');
  assert.equal(d.tone, 'success');
  assert.equal(d.lines[0].newTrade, null);
  assert.equal(d.lines[0].newPrice, 3);
  assert.equal(d.lineCount, 1);
  const bad = normalizeAdjustDoc(null);
  assert.equal(bad.lines.length, 0);
  assert.equal(normalizeAdjustDoc({ status: 'weird' }).statusLabel, 'weird');
});

test('filterAdjusts：日期区间 + 状态', () => {
  const rows = [{ docDate: '2026-12-01', status: 'draft' }, { docDate: '2026-12-10', status: 'confirmed' }];
  assert.equal(filterAdjusts(rows, { range: ['2026-12-05', '2026-12-31'] }).length, 1);
  assert.equal(filterAdjusts(rows, { status: 'draft' }).length, 1);
  assert.equal(filterAdjusts(rows, {}).length, 2);
  assert.deepEqual(summarizeAdjusts([{ lineCount: 2 }, { lineCount: 3 }]), { count: 2, lines: 5 });
});

test('validateAdjust(price)：至少一个新价、不能为负、同商品不能重复', () => {
  const L = (o) => ({ ...blankAdjustLine('price'), sku: 'A', ...o });
  assert.equal(validateAdjust('price', { lines: [] }).ok, false);
  assert.equal(validateAdjust('price', { lines: [L({})] }).errors.lines[0], '至少填一个新价格');
  assert.equal(validateAdjust('price', { lines: [L({ newPrice: -1 })] }).errors.lines[0], '价格不能为负数');
  assert.equal(validateAdjust('price', { lines: [L({ newTrade: 0 })] }).ok, true);
  assert.equal(validateAdjust('price', { lines: [L({ newPrice: 1 }), L({ newPrice: 2 })] }).errors.lines[1], '该商品已在明细里');
});

test('validateAdjust(cost)：要仓库 + 不小于 0 的新成本；同商品不同仓可以并存', () => {
  const L = (o) => ({ ...blankAdjustLine('cost'), sku: 'A', warehouse: '默认仓', ...o });
  assert.equal(validateAdjust('cost', { lines: [L({ warehouse: '', newCost: 1 })] }).errors.lines[0], '请选择仓库');
  assert.equal(validateAdjust('cost', { lines: [L({})] }).errors.lines[0], '请填写不小于 0 的新成本');
  assert.equal(validateAdjust('cost', { lines: [L({ newCost: 0 })] }).ok, true);
  assert.equal(validateAdjust('cost', { lines: [L({ newCost: 1 }), L({ warehouse: '二仓', newCost: 2 })] }).ok, true);
});

test('toAdjustPayload：空价 → null（不改）；成本单带仓库', () => {
  const p = toAdjustPayload('price', { id: null, docDate: '2026-12-13', remark: ' 备注 ', lines: [{ ...blankAdjustLine('price'), sku: 'A', newPrice: 3, newTrade: null, newCost: '' }, { ...blankAdjustLine('price') }] });
  assert.deepEqual(p.lines, [{ sku: 'A', new_price: 3, new_trade: null, new_cost: null, note: '' }]);
  assert.equal(p.remark, '备注');
  assert.equal(p.id, undefined);
  const c = toAdjustPayload('cost', { id: 5, docDate: 'd', remark: '', lines: [{ ...blankAdjustLine('cost'), sku: 'A', warehouse: 'W', newCost: '2.5' }] });
  assert.deepEqual(c.lines, [{ sku: 'A', warehouse: 'W', new_cost: 2.5, note: '' }]);
  assert.equal(c.id, 5);
});

test('estimateDelta / stockPickOptions / adjustToForm', () => {
  assert.equal(estimateDelta({ qty: 10, curCost: 2, newCost: 3 }), 10);
  assert.equal(estimateDelta({ qty: 10, curCost: 2, newCost: null }), 0);
  const opts = stockPickOptions([{ sku: 'A', name: 'a', unit: 'P', warehouse: 'W', qty: 3, cost: 1.5 }, { sku: 'B', name: 'b', warehouse: 'W', qty: 0, cost: 1 }]);
  assert.equal(opts.length, 1);
  assert.equal(opts[0].value, 'A|W');
  const f = adjustToForm(normalizeAdjustDoc(RAW), 'price');
  assert.equal(f.lines[0].curPrice, 2);
  assert.equal(f.lines[0].newPrice, 3);
});

test('ADJUST_KINDS：两种单据各自的权限 / 路径', () => {
  assert.equal(ADJUST_KINDS.price.menuId, 'price_adjust');
  assert.equal(ADJUST_KINDS.cost.listPath, '/stock/cost-adjust');
  assert.ok(ADJUST_KINDS.cost.writePerms.includes('erp.inventory.write'));
});
