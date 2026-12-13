import test from 'node:test';
import assert from 'node:assert/strict';
import {
  blankPartner,
  filterPartners,
  findSameName,
  isCustomer,
  isPartnerOf,
  partnerPage,
  normalizePartnerRow,
  summarizePartners,
  toPartnerPayload,
  validatePartner,
  withBalances,
} from './partner.js';

const raw = [
  { id: 1, kind: 'customer', name: '深圳市宏达电子有限公司', contact: '李工', phone: '13800001111', note: '', created_at: '2026-12-01 10:00:00' },
  { id: 2, kind: 'supplier', name: '东莞胶壳厂', contact: '', phone: '', note: '', created_at: '2026-12-02 10:00:00' },
  { id: 3, kind: 'both', name: '惠州联营', contact: '王', phone: '', note: '兼供应商', created_at: '2026-12-03 10:00:00' },
  { id: 4, kind: 'weird', name: '  脏数据  ' },
  null,
];
const rows = raw.map(normalizePartnerRow);

test('normalizePartnerRow：类型文案 / 脏数据回落', () => {
  assert.equal(rows[0].kindLabel, '客户');
  assert.equal(rows[0].createdAt, '2026-12-01');
  assert.equal(rows[1].kindLabel, '供应商');
  assert.equal(rows[2].kindLabel, '客商');
  assert.equal(rows[3].kind, 'customer');
  assert.equal(rows[3].name, '脏数据');
  assert.equal(rows[4].id, null);
});

test('isCustomer：客户 + 客商算客户，纯供应商不算', () => {
  assert.deepEqual(rows.filter(isCustomer).map((r) => r.id), [1, 3, 4, null]);
});

test('withBalances / summarizePartners / filterPartners', () => {
  const list = withBalances(rows.filter(isCustomer), [{ name: '深圳市宏达电子有限公司', balance: 1600.5 }, { name: '惠州联营', balance: -20 }]);
  assert.equal(list[0].balance, 1600.5);
  assert.equal(list[1].balance, -20);
  assert.equal(list[2].balance, 0);
  assert.deepEqual(summarizePartners(list), { count: 4, owe: 1600.5 });
  assert.deepEqual(filterPartners(list, { owe: 'owe' }).map((r) => r.id), [1]);
  assert.deepEqual(filterPartners(list, { kind: 'both' }).map((r) => r.id), [3]);
  assert.equal(filterPartners(list).length, 4);
});

test('findSameName：忽略大小写 / 首尾空格；排除自己', () => {
  assert.equal(findSameName(rows, ' 惠州联营 ').id, 3);
  assert.equal(findSameName(rows, '惠州联营', 3), null);
  assert.equal(findSameName(rows, ''), null);
});

test('validatePartner：必填 / 同名客户 / 同名供应商（防止后端 upsert 改写别人的档案）/ 电话格式', () => {
  const f = blankPartner();
  assert.equal(validatePartner(f, rows).errors.name, '请填写客户名称');
  assert.match(validatePartner({ ...f, name: '深圳市宏达电子有限公司' }, rows).errors.name, /已有同名客户/);
  assert.match(validatePartner({ ...f, name: '东莞胶壳厂' }, rows).errors.name, /已是供应商/);
  assert.equal(validatePartner({ ...f, name: '新客户甲', phone: '0755-8888 1234' }, rows).ok, true);
  assert.equal(validatePartner({ ...f, name: '新客户甲', phone: 'abc' }, rows).errors.phone, '电话只能含数字、+ - ( ) 空格');
  assert.equal(validatePartner({ ...rows[0] }, rows).ok, true, '编辑自己不算同名');
});

test('toPartnerPayload：新增不带 id；编辑带 id；kind 非法回落客户', () => {
  assert.deepEqual(toPartnerPayload({ id: 0, name: ' 甲 ', kind: 'both', contact: ' 王 ', phone: '1', note: '' }), {
    name: '甲', kind: 'both', contact: '王', phone: '1', note: '',
  });
  assert.equal(toPartnerPayload({ id: 7, name: '乙', kind: 'x' }).id, 7);
  assert.equal(toPartnerPayload({ id: 7, name: '乙', kind: 'x' }).kind, 'customer');
});

test('供应商页：isPartnerOf / partnerPage 口径', () => {
  assert.deepEqual(rows.filter((r) => isPartnerOf(r, 'supplier')).map((r) => r.id), [2, 3]);
  assert.deepEqual(rows.filter((r) => isPartnerOf(r, 'customer')).map((r) => r.id), [1, 3, 4, null]);
  const S = partnerPage('supplier');
  assert.equal(S.writePerm, 'erp.suppliers.write');
  assert.equal(S.docKind, 'po');
  assert.equal(S.balanceLabel, '应付余额');
  assert.equal(partnerPage('nope').kind, 'customer');
  const f = blankPartner('supplier');
  assert.equal(f.kind, 'supplier');
  assert.match(validatePartner({ ...f, name: '深圳市宏达电子有限公司' }, rows, '供应商').errors.name, /已有同名供应商/);
  assert.equal(validatePartner({ ...f, name: '全新供应商' }, rows, '供应商').ok, true);
});

test('窄屏：分类筛选 / 分类列表 / 欠款汇总', async () => {
  const { categoriesOf, filterPartners: fp, summarizeOwe, UNCATEGORIZED } = await import('./partner.js');
  const list = [
    { id: 1, category: '华南', balance: 100 },
    { id: 2, category: '', balance: 0 },
    { id: 3, category: '华东', balance: 50.5 },
    { id: 4, category: '华南', balance: -3 },
  ].map((r) => ({ ...r, kind: 'customer', category: r.category || UNCATEGORIZED }));
  assert.deepEqual(categoriesOf(list), ['华东', '华南', UNCATEGORIZED]);
  assert.deepEqual(fp(list, { category: '华南' }).map((r) => r.id), [1, 4]);
  assert.deepEqual(summarizeOwe(list), { count: 4, owing: 2, owe: 150.5 });
  assert.equal(normalizePartnerRow({ name: 'x' }).category, UNCATEGORIZED);
  assert.equal(normalizePartnerRow({ name: 'x', category: ' 华南 ' }).category, '华南');
});
