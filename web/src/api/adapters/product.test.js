import test from 'node:test';
import assert from 'node:assert/strict';
import {
  unionProducts,
  pageSlice,
  normalizeProduct,
  editState,
  toBackendProduct,
  buildCategoryTree,
  categoryQuery,
  findCategory,
  listQuery,
  READONLY_REASON,
} from './product.js';

const gjpRow = {
  id: 602, sku: '**0001', name: '出库登记本', unit: 'PCS', cost: 1.7567, price: 0, stock_qty: 3,
  category: '办公用品类', category_id: 1033, gjp_id: 2558, is_stop: 0, use_multi_unit: 1,
  units: [{ unit_name: 'PCS', rate: 1, is_base: 1 }, { unit_name: '本', rate: 1, is_base: 0 }],
};
const ownRow = { id: 9, sku: 'Z0001', name: '自有品', unit: 'PCS', cost: '2', price: '3.5', gjp_id: null };

test('normalizeProduct 字段映射与来源', () => {
  const p = normalizeProduct(gjpRow);
  assert.equal(p.code, '**0001');
  assert.equal(p.costPrice, 1.7567);
  assert.equal(p.stock, 3);
  assert.equal(p.source, 'gjp');
  assert.equal(p.useMultiUnit, true);
  assert.equal(p.units.length, 2);
  const o = normalizeProduct(ownRow);
  assert.equal(o.source, 'own');
  assert.equal(o.salePrice, 3.5);
  assert.equal(o.stock, 0);
});

test('editState：管家婆只读，自有需权限', () => {
  assert.deepEqual(editState(normalizeProduct(gjpRow), true), { editable: false, reason: READONLY_REASON });
  assert.equal(editState(normalizeProduct(ownRow), false).editable, false);
  assert.equal(editState(normalizeProduct(ownRow), true).editable, true);
});

test('toBackendProduct', () => {
  const p = normalizeProduct(ownRow);
  const body = toBackendProduct({ ...p, code: ' Z0001 ', forceDupName: true });
  assert.equal(body.sku, 'Z0001');
  assert.equal(body.id, 9);
  assert.equal(body.cost, 2);
  assert.equal(body.price, 3.5);
  assert.equal(body.force_dup_name, true);
  assert.equal('force_dup_barcode' in body, false);
  assert.equal('units' in body, false);
  assert.equal(toBackendProduct({ code: 'A', name: 'B' }).unit, 'PCS');
});

test('buildCategoryTree：父子、排序、未分类置末', () => {
  const rows = [
    { id: 1001, parent_id: 0, name: '端子类', sort_order: 1 },
    { id: 1020, parent_id: 1001, name: 'TE', sort_order: 1 },
    { id: 1021, parent_id: 1001, name: 'JAE', sort_order: 2 },
    { id: 0, parent_id: 0, name: '未分类', sort_order: 0 },
    { id: 1002, parent_id: 0, name: '胶壳类', sort_order: 2 },
  ];
  const t = buildCategoryTree(rows);
  assert.deepEqual(t.map((n) => n.label), ['端子类', '胶壳类', '未分类']);
  assert.deepEqual(t[0].children.map((n) => n.label), ['TE', 'JAE']);
});

test('categoryQuery / listQuery', () => {
  assert.deepEqual(categoryQuery({ id: 'all' }), {});
  assert.deepEqual(categoryQuery({ id: 0 }), { category: '未分类' });
  assert.deepEqual(categoryQuery({ id: 1001 }), { category_id: 1001 });
  assert.deepEqual(listQuery({ q: ' 笔 ', node: { id: 1001 }, page: 3, pageSize: 20 }), {
    category_id: 1001, limit: 20, offset: 40, q: '笔',
  });
  assert.deepEqual(listQuery({ q: '', node: null, page: 1, pageSize: 20 }), { limit: 20, offset: 0 });
});

test('unionProducts：按 id 去重、保留首次顺序；pageSlice 本地分页', () => {
  const a = [{ id: 1 }, { id: 2 }];
  const b = [{ id: 2 }, { id: 3 }];
  assert.deepEqual(unionProducts([a, b]).map((p) => p.id), [1, 2, 3]);
  assert.deepEqual(unionProducts([]), []);
  assert.deepEqual(unionProducts(null), []);
  const rows = [1, 2, 3, 4, 5].map((id) => ({ id }));
  assert.deepEqual(pageSlice(rows, 2, 2).map((p) => p.id), [3, 4]);
  assert.deepEqual(pageSlice(rows, 3, 2).map((p) => p.id), [5]);
  assert.deepEqual(pageSlice(rows, 9, 2), []);
});

test('findCategory：按 id（数字或字符串）递归找节点，含 0=未分类', () => {
  const tree = [{ id: 10, children: [{ id: 11, children: [] }] }, { id: 0, children: [] }];
  assert.equal(findCategory(tree, 11).id, 11);
  assert.equal(findCategory(tree, '11').id, 11);
  assert.equal(findCategory(tree, 0).id, 0);
  assert.equal(findCategory(tree, 99), null);
  assert.equal(findCategory(tree, ''), null);
  assert.equal(findCategory(null, 1), null);
});

test('窄屏：库存含箱盘拆分 / 一行文案 / 本地库存排序 / 查询参数', async () => {
  const { stockBreakdown, stockText, sortByStock, stockValueOf, listQuery: lq } = await import('./product.js');
  const units = [{ name: '个', rate: 1, isBase: true }, { name: '盘', rate: 39000 }, { name: '箱', rate: 39000 * 2 + 1 }];
  assert.equal(stockBreakdown(3523000, [{ name: 'PCS', rate: 1 }, { name: '盘', rate: 3000000 }, { name: '箱', rate: 39000 }]), '1盘,13箱');
  assert.equal(stockBreakdown(500, units), '');
  assert.equal(stockBreakdown(0, units), '');
  assert.equal(stockBreakdown(100, undefined), '');
  assert.equal(stockText({ stock: 1200, unit: 'PCS', units: [{ name: '箱', rate: 100 }] }), '1,200PCS(12箱)');
  assert.equal(stockText({ stock: 5, unit: '个', units: [] }), '5个');
  const rows = [{ stock: 1, costPrice: 2 }, { stock: 5, costPrice: 1 }, { stock: 3, costPrice: 10 }];
  assert.deepEqual(sortByStock(rows, 'desc').map((r) => r.stock), [5, 3, 1]);
  assert.deepEqual(sortByStock(rows, 'asc').map((r) => r.stock), [1, 3, 5]);
  assert.equal(sortByStock(rows, '').length, 3);
  assert.equal(stockValueOf(rows), 37);
  assert.deepEqual(lq({ page: 1, pageSize: 20, warehouse: ' 一仓 ', order: 'stock_desc' }), { limit: 20, offset: 0, warehouse: '一仓', order: 'stock_desc' });
  assert.deepEqual(lq({ page: 1, pageSize: 20 }), { limit: 20, offset: 0 });
});

test('priceText：去末尾 0、最多 4 位、不加千分位', async () => {
  const { priceText } = await import('./product.js');
  assert.equal(priceText(0), '¥ 0');
  assert.equal(priceText(1.2), '¥ 1.2');
  assert.equal(priceText(0.06), '¥ 0.06');
  assert.equal(priceText(1234.56789), '¥ 1234.5679');
  assert.equal(priceText('x'), '¥ 0');
});
