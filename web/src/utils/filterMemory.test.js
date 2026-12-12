import test from 'node:test';
import assert from 'node:assert/strict';
import { isEmptyFilter, loadFilter, memoryKey, saveFilter } from './filterMemory.js';

function fakeStorage() {
  const m = new Map();
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), _m: m };
}

test('key 按账号 + 页面区分', () => {
  assert.notEqual(memoryKey('陈犇', 'sale-orders'), memoryKey('李四', 'sale-orders'));
  assert.notEqual(memoryKey('陈犇', 'sale-orders'), memoryKey('陈犇', 'products'));
  assert.ok(memoryKey('', 'x').includes(':-:'));
});

test('isEmptyFilter', () => {
  assert.equal(isEmptyFilter({ date: '', status: '', range: [] }), true);
  assert.equal(isEmptyFilter({ date: '', range: ['', ''] }), true);
  assert.equal(isEmptyFilter({ date: 'this_year' }), false);
  assert.equal(isEmptyFilter({ nodes: [0] }), false);
  assert.equal(isEmptyFilter(null), true);
});

test('存取往返，且账号隔离', () => {
  const s = fakeStorage();
  saveFilter('甲', 'so', { date: 'this_year', status: 'draft' }, s);
  assert.deepEqual(loadFilter('甲', 'so', s), { date: 'this_year', status: 'draft' });
  assert.equal(loadFilter('乙', 'so', s), null);
});

test('清空后移除键；坏数据返回 null', () => {
  const s = fakeStorage();
  saveFilter('甲', 'so', { date: 'today' }, s);
  saveFilter('甲', 'so', { date: '', status: '' }, s);
  assert.equal(s._m.size, 0);
  s.setItem(memoryKey('甲', 'so'), '{oops');
  assert.equal(loadFilter('甲', 'so', s), null);
  s.setItem(memoryKey('甲', 'so'), '[1]');
  assert.equal(loadFilter('甲', 'so', s), null);
});

test('storage 抛错时静默', () => {
  const bad = { getItem: () => { throw new Error('x'); }, setItem: () => { throw new Error('x'); }, removeItem: () => {} };
  assert.equal(loadFilter('甲', 'so', bad), null);
  assert.doesNotThrow(() => saveFilter('甲', 'so', { a: 1 }, bad));
});
