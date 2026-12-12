import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizePartner, filterPartners, sortPartners, pageSlice } from './partner.js';

test('normalizePartner：kind 映射', () => {
  const c = normalizePartner({ id: 1, kind: 'customer', name: '阿里', contact: '张三', phone: '13800138000', category: '电商', created_at: '2024-01-01' });
  assert.equal(c.kind, 'customer');
  assert.equal(c.kindLabel, '客户');

  const s = normalizePartner({ id: 2, kind: 'supplier', name: '京东', contact: '李四', phone: '13900139000', category: '物流', created_at: '2024-01-02' });
  assert.equal(s.kind, 'supplier');
  assert.equal(s.kindLabel, '供应商');

  const b = normalizePartner({ id: 3, kind: 'both', name: '腾讯', contact: '王五', phone: '14000140000', category: '互联网', created_at: '2024-01-03' });
  assert.equal(b.kind, 'both');
  assert.equal(b.kindLabel, '客户/供应商');

  const o = normalizePartner({ id: 4, kind: 'unknown', name: '字节', contact: '赵六', phone: '14100141000', category: '科技', created_at: '2024-01-04' });
  assert.equal(o.kind, 'unknown');
  assert.equal(o.kindLabel, '');
});

test('normalizePartner：缺字段 / null / 脏数据兜底', () => {
  const r1 = normalizePartner({});
  assert.equal(r1.name, '');
  assert.equal(r1.kind, '');
  assert.equal(r1.kindLabel, '');
  assert.equal(r1.category, '未分类');
  assert.equal(r1.contact, '');
  assert.equal(r1.phone, '');
  assert.equal(r1.note, '');
  assert.equal(r1.createdAt, '');
  assert.equal(r1.id, null);

  const r2 = normalizePartner({ id: null, kind: null, name: null, contact: null, phone: null, category: null, created_at: null });
  assert.equal(r2.id, null);
  assert.equal(r2.kind, '');
  assert.equal(r2.kindLabel, '');
  assert.equal(r2.category, '未分类');
  assert.equal(r2.contact, '');
  assert.equal(r2.phone, '');
  assert.equal(r2.note, '');
  assert.equal(r2.createdAt, '');
});

test('filterPartners：空关键字原样返回', () => {
  const rows = [
    { name: '阿里', contact: '张三', phone: '13800138000', category: '电商' },
    { name: '京东', contact: '李四', phone: '13900139000', category: '物流' },
  ];
  assert.deepEqual(filterPartners(rows, ''), rows);
  assert.deepEqual(filterPartners(rows, null), rows);
  assert.deepEqual(filterPartners(rows, undefined), rows);
  assert.deepEqual(filterPartners(rows, '   '), rows);
});

test('filterPartners：大小写匹配 & 多字段匹配', () => {
  const rows = [
    { name: '阿里', contact: 'Jack', phone: '13800138000', category: '电商' },
    { name: '京东', contact: 'Lily', phone: '13900139000', category: '物流' },
  ];
  // 'a'：仅阿里(name)含 a；Jack 含 a，但阿里已命中，仍 1 条
  assert.equal(filterPartners(rows, 'a').length, 1);
  // 'A'：同上（不区分大小写）
  assert.equal(filterPartners(rows, 'A').length, 1);
  // 'jack'：匹配 contact
  assert.equal(filterPartners(rows, 'jack').length, 1);
  // '138'：匹配 phone
  assert.equal(filterPartners(rows, '138').length, 1);
  // '电商'：匹配 category
  assert.equal(filterPartners(rows, '电商').length, 1);
  // '物流'：匹配 category
  assert.equal(filterPartners(rows, '物流').length, 1);
});

test('sortPartners：中文排序、不改原数组', () => {
  const rows = [
    { name: '中山', id: 1 },
    { name: '阿里', id: 2 },
    { name: '北京', id: 3 },
  ];
  const sorted = sortPartners(rows);
  // zh-CN 升序：阿里(a) < 北京(b) < 中山(z)
  assert.deepEqual(sorted.map(r => r.name), ['阿里', '北京', '中山']);
  // 原数组不变
  assert.deepEqual(rows.map(r => r.name), ['中山', '阿里', '北京']);
});

test('pageSlice：再导出可用', () => {
  const rows = [1, 2, 3, 4, 5];
  assert.deepEqual(pageSlice(rows, 1, 2), [1, 2]);
  assert.deepEqual(pageSlice(rows, 2, 2), [3, 4]);
  assert.deepEqual(pageSlice(rows, 3, 2), [5]);
  assert.deepEqual(pageSlice(rows, 9, 2), []);
});
