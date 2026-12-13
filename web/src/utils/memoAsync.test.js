import test from 'node:test';
import assert from 'node:assert/strict';
import { memoAsync } from './memoAsync.js';

test('TTL 内复用结果，过期重取', async () => {
  let t = 1000;
  let n = 0;
  const f = memoAsync(async () => ++n, 500, () => t);
  assert.equal(await f(), 1);
  t += 400;
  assert.equal(await f(), 1);
  t += 200;
  assert.equal(await f(), 2);
  assert.equal(n, 2);
});

test('进行中的请求合并成一个', async () => {
  let n = 0;
  const f = memoAsync(() => new Promise((r) => setTimeout(() => r(++n), 10)), 1000);
  const [a, b, c] = await Promise.all([f(), f(), f()]);
  assert.deepEqual([a, b, c], [1, 1, 1]);
  assert.equal(n, 1);
});

test('失败不缓存，下次重取', async () => {
  let n = 0;
  const f = memoAsync(async () => {
    if (++n === 1) throw new Error('boom');
    return 'ok';
  }, 1000);
  await assert.rejects(f(), /boom/);
  assert.equal(await f(), 'ok');
  assert.equal(n, 2);
});

test('reset 立刻失效，且不被旧的进行中请求写回', async () => {
  let n = 0;
  const f = memoAsync(async () => ++n, 1000);
  assert.equal(await f(), 1);
  f.reset();
  assert.equal(await f(), 2);

  let release;
  let m = 0;
  const g = memoAsync(() => new Promise((r) => (release = () => r(++m))), 1000);
  const p1 = g();
  g.reset();
  release();
  await p1;
  const p2 = g();
  release();
  assert.equal(await p2, 2);
});
