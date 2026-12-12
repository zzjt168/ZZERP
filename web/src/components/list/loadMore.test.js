import test from 'node:test';
import assert from 'node:assert/strict';
import { mergePage, remaining, sliceUpTo, visibleCount } from './loadMore.js';

test('remaining / visibleCount', () => {
  assert.equal(remaining(45, 1, 20), 25);
  assert.equal(remaining(45, 3, 20), 0);
  assert.equal(remaining(0, 1, 20), 0);
  assert.equal(visibleCount(45, 2, 20), 40);
  assert.equal(visibleCount(45, 5, 20), 45);
  assert.equal(visibleCount(10, 0, 20), 10);
});

test('sliceUpTo 累计露出', () => {
  const rows = Array.from({ length: 45 }, (_, i) => ({ id: i }));
  assert.equal(sliceUpTo(rows, 1, 20).length, 20);
  assert.equal(sliceUpTo(rows, 2, 20).length, 40);
  assert.equal(sliceUpTo(rows, 3, 20).length, 45);
  assert.deepEqual(sliceUpTo(null, 1, 20), []);
});

test('mergePage：第 1 页覆盖、后续追加并去重', () => {
  const a = [{ id: 1 }, { id: 2 }];
  const b = [{ id: 2 }, { id: 3 }];
  assert.deepEqual(mergePage(a, b, 1), b);
  assert.deepEqual(mergePage(a, b, 2).map((r) => r.id), [1, 2, 3]);
});
