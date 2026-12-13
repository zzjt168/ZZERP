import test from 'node:test';
import assert from 'node:assert/strict';
import { OS_PAGES, OS_TABS, allFields, buildPatch, changedPaths, flattenSettings, getPath, setPath, validateOs } from './osSettings.js';

const TREE = {
  basic: { archive: { dup_name: 'deny', repurchase_days: 55 }, general: { qty_decimals: 2, zero_amount_prompt_at: ['post'] } },
  company: { name: '某公司' },
  industry: { general: { spec_mgmt: true } },
};

test('两个菜单页的页签互不重叠，合起来覆盖全部页签', () => {
  const a = OS_PAGES.s_basic.tabs;
  const b = OS_PAGES.s_doc.tabs;
  assert.equal(a.filter((t) => b.includes(t)).length, 0);
  assert.deepEqual([...a, ...b].sort(), Object.keys(OS_TABS).sort());
});

test('schema：路径唯一，radio / select 都有选项，选项值不重复', () => {
  const seen = new Set();
  for (const f of allFields(Object.keys(OS_TABS))) {
    assert.equal(seen.has(f.path), false, `重复路径 ${f.path}`);
    seen.add(f.path);
    if (['radio', 'select', 'checks'].includes(f.type)) {
      assert.ok(f.options.length >= 2 || f.type === 'checks', f.path);
      assert.equal(new Set(f.options.map((o) => o.v)).size, f.options.length, `${f.path} 选项值重复`);
    }
  }
  assert.ok(seen.size > 60);
});

test('getPath / setPath：缺失走 fallback，setPath 逐层建树', () => {
  assert.equal(getPath(TREE, 'basic.archive.dup_name'), 'deny');
  assert.equal(getPath(TREE, 'basic.nope.x', 'fb'), 'fb');
  assert.equal(getPath(null, 'a.b', 1), 1);
  assert.deepEqual(setPath({}, 'a.b.c', 3), { a: { b: { c: 3 } } });
});

test('flattenSettings：只摊平本页路径，缺失的不出现；数组 / 数字 / 布尔按类型归一', () => {
  const flat = flattenSettings(TREE, OS_PAGES.s_basic.tabs);
  assert.equal(flat['basic.archive.dup_name'], 'deny');
  assert.equal(flat['basic.archive.repurchase_days'], 55);
  assert.deepEqual(flat['basic.general.zero_amount_prompt_at'], ['post']);
  assert.equal(flat['company.name'], '某公司');
  assert.equal(flat['industry.general.spec_mgmt'], true);
  assert.equal('basic.psi.allow_below_cost' in flat, false);
  assert.equal('basic.psi.allow_below_cost' in flattenSettings(TREE, OS_PAGES.s_doc.tabs), false);
});

test('changedPaths / buildPatch：只带改动的路径，补丁是嵌套树', () => {
  const base = flattenSettings(TREE, OS_PAGES.s_basic.tabs);
  const cur = { ...base, 'basic.archive.dup_name': 'allow', 'basic.general.zero_amount_prompt_at': ['draft', 'post'] };
  const paths = changedPaths(base, cur);
  assert.deepEqual(paths.sort(), ['basic.archive.dup_name', 'basic.general.zero_amount_prompt_at']);
  assert.deepEqual(buildPatch(cur, paths), { basic: { archive: { dup_name: 'allow' }, general: { zero_amount_prompt_at: ['draft', 'post'] } } });
  assert.deepEqual(changedPaths(base, { ...base }), []);
});

test('validateOs：复购天数 0 ~ 3650', () => {
  assert.equal(validateOs({ 'basic.archive.repurchase_days': 55 }).ok, true);
  assert.equal(validateOs({ 'basic.archive.repurchase_days': -1 }).ok, false);
  assert.equal(validateOs({ 'basic.archive.repurchase_days': 99999 }).ok, false);
  assert.equal(validateOs({}).ok, true);
});
