import test from 'node:test';
import assert from 'node:assert/strict';
import { toNum, toStr, asArray, asObj, objList } from './safe.js';

test('toNum：异常类型都回落 0', () => {
  for (const v of [undefined, null, NaN, Infinity, -Infinity, 'abc', {}, [], [1], () => 1, true && {}]) assert.equal(toNum(v), 0, String(v));
  assert.equal(toNum('12.5'), 12.5);
  assert.equal(toNum(-3), -3);
  assert.equal(toNum(' 7 '), 7);
  assert.equal(toNum(''), 0);
});

test('toStr', () => {
  assert.equal(toStr(null), '');
  assert.equal(toStr(undefined), '');
  assert.equal(toStr({ a: 1 }), '');
  assert.equal(toStr([1]), '');
  assert.equal(toStr(12), '12');
  assert.equal(toStr(false), 'false');
  assert.equal(toStr('x'), 'x');
});

test('asArray / asObj / objList', () => {
  assert.deepEqual(asArray(null), []);
  assert.deepEqual(asArray({ length: 1 }), []);
  assert.deepEqual(asArray('abc'), []);
  assert.deepEqual(asObj([1]), {});
  assert.deepEqual(asObj(null), {});
  assert.deepEqual(objList([1, null, { a: 1 }, "x"]), [{ a: 1 }]);
});
