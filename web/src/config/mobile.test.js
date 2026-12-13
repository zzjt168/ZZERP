import { test } from 'node:test';
import assert from 'node:assert/strict';
import { menuConfig, flatMenuItems } from './menu.js';
import {
  GROUP_GRID, ITEM_DESC, ME_ENTRIES, QUICK_DEFAULT, QUICK_POOL, QUICK_RECENT, QUICK_TITLE, REPORT_CENTER,
  groupSections, indexItems, latestPosted, meEntries, quickItems, reportSections, searchFunctions,
} from './mobile.js';

const ids = new Set(indexItems(menuConfig).keys());

test('配置里引用的菜单项 id 都真实存在（防拼写错）', () => {
  for (const g of GROUP_GRID) assert.ok(menuConfig.find((m) => m.id === g.id), `分组 ${g.id}`);
  for (const id of [...QUICK_DEFAULT, ...QUICK_POOL, ...Object.keys(QUICK_RECENT)]) assert.ok(ids.has(id), `快捷 ${id}`);
  for (const s of REPORT_CENTER) for (const id of s.ids) assert.ok(ids.has(id), `报表中心 ${id}`);
  for (const id of Object.keys(ITEM_DESC)) assert.ok(ids.has(id), `说明 ${id}`);
  for (const id of Object.keys(QUICK_TITLE)) assert.ok(ids.has(id), `快捷别名 ${id}`);
  for (const e of ME_ENTRIES) if (e.menuId) assert.ok(ids.has(e.menuId), `我的 ${e.menuId}`);
});

test('「我的」入口里的分组页对应的菜单分组都存在', () => {
  for (const e of ME_ENTRIES) {
    const m = /^\/m\/group\/(.+)$/.exec(e.to);
    if (m) assert.ok(menuConfig.find((g) => g.id === m[1]), e.to);
  }
});

test('报表中心：经营概况 → 进货 → 销售 → 库存 → 财务 → 业务，每组带说明，空组不出', () => {
  const sec = reportSections(menuConfig);
  assert.deepEqual(sec.map((s) => s.title), ['', '进货', '销售', '库存', '财务', '业务']);
  const titles = (name) => sec.find((s) => s.title === name).items.map((i) => i.title);
  for (const t of ['库存查询', '历史库存查询', '库存分布表', '库存周转率报表', 'RFID报表']) assert.ok(titles('库存').includes(t), t);
  for (const t of ['利润表', '资产负债表', '利润分析', '费用报表']) assert.ok(titles('财务').includes(t), t);
  for (const t of ['价格跟踪报表', '赠品报表']) assert.ok(titles('业务').includes(t), t);
  assert.ok(sec.every((s) => new Set(s.items.map((i) => i.path)).size === s.items.length), '同组无重复路径');
  assert.equal(sec[0].items[0].path, '/overview');
  assert.equal(sec[0].items[0].desc, ITEM_DESC.overview);
  const trimmed = reportSections(menuConfig.filter((m) => m.id !== 'overview'));
  assert.deepEqual(trimmed.map((s) => s.title), ['进货', '销售', '库存', '财务', '业务']);
  const noPrice = reportSections(menuConfig.map((m) => (m.columns ? { ...m, children: m.children.filter((c) => c.id !== 'r_price_track' && c.id !== 'r_gift' && c.id !== 'history' && c.id !== 'drafts') } : m)));
  assert.ok(!noPrice.some((s) => s.title === '业务'), '菜单里没有就不出现');
});

test('「我的」入口：审核中心取菜单里的业务草稿页；菜单没有 / 无权限的入口不出现', () => {
  const all = meEntries(menuConfig, () => true);
  assert.deepEqual(all.map((e) => e.key), ['operator', 'archive', 'settings', 'audit', 'ui', 'help', 'smart', 'service']);
  assert.equal(all.find((e) => e.key === 'audit').to, '/drafts');
  const noOp = meEntries(menuConfig, (p) => p !== 'erp.operators');
  assert.ok(!noOp.some((e) => e.key === 'operator'));
  const noDrafts = meEntries(menuConfig.map((m) => (m.columns ? { ...m, children: m.children.filter((c) => c.id !== 'drafts') } : m)), () => true);
  assert.ok(!noDrafts.some((e) => e.key === 'audit'));
});

test('快捷功能：默认项按顺序取菜单项；已保存的列表优先；不存在的略过', () => {
  assert.deepEqual(quickItems(menuConfig).map((i) => i.id), QUICK_DEFAULT);
  assert.equal(quickItems(menuConfig).find((i) => i.id === 'customer_recon').title, '往来欠款');
  assert.equal(quickItems(menuConfig).find((i) => i.id === 'goods_list').quick.text, '新增商品');
  for (const id of ['stock_query', 'goods_list', 'r_price_track', 'overview', 'history', 'r_profit_analysis']) assert.ok(QUICK_DEFAULT.includes(id), id);
  assert.deepEqual(quickItems(menuConfig, ['so', 'nope', 'receipt']).map((i) => i.id), ['so', 'receipt']);
  assert.deepEqual(quickItems(menuConfig, []).map((i) => i.id), QUICK_DEFAULT);
});

test('功能搜索：标题命中、去重、限量；空词无结果', () => {
  assert.deepEqual(searchFunctions(menuConfig, ''), []);
  const hit = searchFunctions(menuConfig, '销售订单');
  assert.ok(hit.length >= 1 && hit.every((h) => h.title.includes('销售订单')));
  assert.equal(new Set(hit.map((h) => h.path)).size, hit.length);
  assert.ok(searchFunctions(menuConfig, '表', 3).length <= 3);
  assert.ok(flatMenuItems().length > 100);
});

test('功能分组页：按列分段，项带说明字段', () => {
  const g = menuConfig.find((m) => m.id === 'purchase');
  const sec = groupSections(g);
  assert.deepEqual(sec.map((s) => s.title), ['进货业务', '进货报表']);
  assert.equal(sec[1].items.find((i) => i.id === 'purchase_analysis').desc, ITEM_DESC.purchase_analysis);
  assert.deepEqual(groupSections(null), []);
});

test('最近一张非草稿非作废单据', () => {
  assert.equal(latestPosted([]), null);
  const rows = [{ phase: 'draft', totalAmt: 1 }, { phase: 'void', totalAmt: 2 }, { phase: 'posted', totalAmt: 3 }, { phase: 'done', totalAmt: 4 }];
  assert.equal(latestPosted(rows).totalAmt, 3);
});
