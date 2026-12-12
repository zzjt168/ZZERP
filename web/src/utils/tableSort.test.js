import test from 'node:test';
import assert from 'node:assert/strict';
import { matchKeyword, orderOf, pageOf, sortByProp } from './tableSort.js';

test('sortByProp：数字按数值、中文按拼音，稳定，不改原数组', () => {
  const rows = [{ n: '乙', v: 10 }, { n: '甲', v: 2 }, { n: '丙', v: 10 }];
  assert.deepEqual(sortByProp(rows, 'v', 'asc').map((r) => r.n), ['甲', '乙', '丙']);
  assert.deepEqual(sortByProp(rows, 'v', 'desc').map((r) => r.n), ['乙', '丙', '甲']);
  assert.deepEqual(sortByProp(rows, 'n', 'asc').map((r) => r.n), ['丙', '甲', '乙']);
  assert.deepEqual(rows.map((r) => r.n), ['乙', '甲', '丙']);
  assert.equal(sortByProp(rows, 'v', ''), rows);
  assert.equal(sortByProp(rows, '', 'asc'), rows);
});

test('sortByProp：编号按自然序（A2 < A10），空值排前', () => {
  const rows = [{ c: 'A10' }, { c: 'A2' }, { c: null }];
  assert.deepEqual(sortByProp(rows, 'c', 'asc').map((r) => r.c), [null, 'A2', 'A10']);
});

test('pageOf / orderOf', () => {
  assert.deepEqual(pageOf([1, 2, 3, 4, 5], 2, 2), [3, 4]);
  assert.deepEqual(pageOf([1, 2, 3], 0, 0), [1, 2, 3]);
  assert.deepEqual(pageOf(null, 1, 10), []);
  assert.equal(orderOf('ascending'), 'asc');
  assert.equal(orderOf('descending'), 'desc');
  assert.equal(orderOf(null), '');
});

test('matchKeyword：多词全部命中，字段可为函数，大小写不敏感', () => {
  const r = { name: '深圳宏达 Electronics', phone: '13800001111' };
  assert.equal(matchKeyword(r, '', ['name']), true);
  assert.equal(matchKeyword(r, '宏达 electro', ['name', 'phone']), true);
  assert.equal(matchKeyword(r, '宏达 0000', ['name']), false);
  assert.equal(matchKeyword(r, '1111', ['name', (x) => x.phone]), true);
});
