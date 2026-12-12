import test from 'node:test';
import assert from 'node:assert/strict';
import {
  CATEGORY_KINDS,
  blankCategory,
  categoryKind,
  deleteWarning,
  descendantIds,
  filterCategories,
  normalizeCategoryRows,
  parentOptions,
  toCategoryPayload,
  validateCategory,
} from './partnerCategory.js';

// 夹具字段取自 PartnerClassStore.list（DFS 展开，带 depth）
const rows = normalizeCategoryRows([
  { id: 'c1', name: '未分类', parent_id: '', sort: 1, system: true, depth: 0 },
  { id: 'c2', name: '华南', parent_id: '', sort: 2, depth: 0, source: 'manual' },
  { id: 'c3', name: '深圳', parent_id: 'c2', sort: 3, depth: 1 },
  { id: 'c4', name: '南山', parent_id: 'c3', sort: 4, depth: 2, source: 'gjp' },
  { id: 'c5', name: '华东', parent_id: '', sort: 5, depth: 0 },
  null,
]);

test('CATEGORY_KINDS：三种分类（客户 / 供应商 / 商品）路径 / 路由名 / 菜单 id 不重复，权限各自独立', () => {
  const ks = Object.values(CATEGORY_KINDS);
  for (const k of ['listPath', 'routeName', 'menuId', 'tableKey']) assert.equal(new Set(ks.map((x) => x[k])).size, 3, k);
  assert.equal(categoryKind('supplier').writePerm, 'erp.suppliers.write');
  assert.equal(categoryKind('nope').kind, 'customer');
});

test('normalizeCategoryRows：系统分类 / 来源 / depth', () => {
  assert.equal(rows.length, 5);
  assert.equal(rows[0].system, true);
  assert.equal(rows[3].source, '管家婆');
  assert.equal(rows[1].source, '手工');
  assert.equal(rows[3].depth, 2);
  assert.equal(rows[3].parentId, 'c3');
});

test('descendantIds / parentOptions：排除自己和下级，label 按层级缩进', () => {
  assert.deepEqual([...descendantIds(rows, 'c2')].sort(), ['c3', 'c4']);
  assert.deepEqual(parentOptions(rows, 'c2').map((o) => o.value), ['c1', 'c5']);
  assert.equal(parentOptions(rows).length, 5);
  assert.equal(parentOptions(rows).find((o) => o.value === 'c4').label, '　　南山');
});

test('filterCategories：命中保留祖先和下级', () => {
  assert.deepEqual(filterCategories(rows, '南山').map((r) => r.id), ['c2', 'c3', 'c4']);
  assert.deepEqual(filterCategories(rows, '深圳').map((r) => r.id), ['c2', 'c3', 'c4']);
  assert.equal(filterCategories(rows, '').length, 5);
  assert.deepEqual(filterCategories(rows, '不存在'), []);
});

test('validateCategory：必填 / 同级重名 / 系统分类不改名 / 不能挪进自己的下级', () => {
  assert.equal(validateCategory(blankCategory(), rows).errors.name, '请填写分类名称');
  assert.match(validateCategory({ ...blankCategory(''), name: '华南' }, rows).errors.name, /同一上级下已有「华南」/);
  assert.equal(validateCategory({ ...blankCategory('c3'), name: '华南' }, rows).ok, true, '不同上级可以重名');
  assert.match(validateCategory({ id: 'c1', name: '其它', parentId: '' }, rows).errors.name, /系统分类/);
  assert.equal(validateCategory({ id: 'c1', name: '未分类', parentId: '' }, rows).ok, true);
  assert.equal(validateCategory({ id: 'c2', name: '华南', parentId: 'c4' }, rows).errors.parentId, '不能把分类挪到自己或自己的下级里');
  assert.equal(validateCategory({ id: 'c2', name: '华南', parentId: 'c2' }, rows).errors.parentId, '不能把分类挪到自己或自己的下级里');
  assert.equal(validateCategory({ id: 'c3', name: '深圳', parentId: 'c5' }, rows).ok, true, '改上级到别处可以');
});

test('toCategoryPayload / deleteWarning', () => {
  assert.deepEqual(toCategoryPayload({ id: '', name: ' 华北 ', parentId: '' }, 'supplier'), { kind: 'supplier', name: '华北', parent_id: '' });
  assert.deepEqual(toCategoryPayload({ id: 'c3', name: '深圳', parentId: 'c2' }, 'customer'), { kind: 'customer', name: '深圳', parent_id: 'c2', id: 'c3' });
  assert.match(deleteWarning(rows, rows[1]), /2 个下级分类会一并删除/);
  assert.equal(deleteWarning(rows, rows[4]), '确定删除分类「华东」？');
});

test('第十一批：商品分类（goods）走 /api/erp/product-categories，数字 id / level→depth / source', () => {
  const K = categoryKind('goods');
  assert.equal(K.product, true);
  assert.equal(K.api.save, '/api/erp/product-categories');
  assert.equal(K.writePerm, 'erp.products.write');
  const rows = normalizeCategoryRows([
    { id: 10, parent_id: 0, name: '连接器', level: 1, name_path: '连接器', sort_order: 0 },
    { id: 900001, parent_id: 10, name: '端子', level: 2, name_path: '连接器/端子', sort_order: 1, source: 'local' },
    { id: 0, parent_id: 0, name: '未分类', level: 1 },
  ], 'goods');
  assert.deepEqual(rows.map((r) => [r.id, r.parentId, r.depth, r.source, r.system]), [['10', '', 0, '管家婆', false], ['900001', '10', 1, '手工', false], ['0', '', 0, '管家婆', true]]);
  // payload：id / parent_id 是数字；一级分类 parent_id 也要带 0（否则后端当成「不改上级」）
  assert.deepEqual(toCategoryPayload({ id: '900001', name: ' 端子 ', parentId: '10' }, 'goods'), { name: '端子', parent_id: 10, id: 900001 });
  assert.deepEqual(toCategoryPayload({ id: '', name: '新类', parentId: '' }, 'goods'), { name: '新类', parent_id: 0 });
  assert.match(deleteWarning(rows, rows[0], 'goods'), /管家婆同步/);
  assert.doesNotMatch(deleteWarning(rows, rows[1], 'goods'), /管家婆同步/);
  assert.match(deleteWarning(rows, rows[1], 'goods'), /不能删除/);
  // 老的客户 / 供应商分类不受影响
  assert.deepEqual(toCategoryPayload({ id: 'c1', name: 'A', parentId: '' }, 'customer'), { kind: 'customer', name: 'A', parent_id: '', id: 'c1' });
});
