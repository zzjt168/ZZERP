import { test } from 'node:test';
import assert from 'node:assert/strict';
import { LONG_PRESS_MOVE_PX, LONG_PRESS_MS, toggleKey } from './selection.js';

test('toggleKey：没有则加、有则去，不改原数组', () => {
  const a = [1, 2];
  assert.deepEqual(toggleKey(a, 3), [1, 2, 3]);
  assert.deepEqual(toggleKey(a, 2), [1]);
  assert.deepEqual(a, [1, 2]);
  assert.deepEqual(toggleKey(null, 'x'), ['x']);
});

test('长按阈值：450ms、移动 10px 内', () => {
  assert.equal(LONG_PRESS_MS, 450);
  assert.equal(LONG_PRESS_MOVE_PX, 10);
});
