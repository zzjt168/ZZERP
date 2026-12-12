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

test('CATEGORY_KINDS：两种分类路径 / 路由名 / 菜单 id 不重复，权限各自独立', () => {
  const ks = Object.values(CATEGORY_KINDS);
  for (const k of ['listPath', 'routeName', 'menuId', 'tableKey']) assert.equal(new Set(ks.map((x) => x[k])).size, 2, k);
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
