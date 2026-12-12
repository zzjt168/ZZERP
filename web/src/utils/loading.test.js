import test from 'node:test';
import assert from 'node:assert/strict';
import { createLoadingTracker } from './loading.js';

// 假时钟：手动推进
function fake() {
  let t = 0;
  let id = 0;
  const timers = new Map();
  return {
    now: () => t,
    setTimer: (fn, ms) => (timers.set(++id, { fn, at: t + ms }), id),
    clearTimer: (i) => timers.delete(i),
    tick(ms) {
      const end = t + ms;
      for (;;) {
        const next = [...timers.entries()].filter(([, v]) => v.at <= end).sort((a, b) => a[1].at - b[1].at)[0];
        if (!next) break;
        t = next[1].at;
        timers.delete(next[0]);
        next[1].fn();
      }
      t = end;
    },
  };
}

function make(opts = {}) {
  const f = fake();
  const log = [];
  const tr = createLoadingTracker({ delay: 150, minShow: 300, onChange: (v) => log.push(v), ...f, ...opts });
  return { f, log, tr };
}

test('快请求（<150ms）不显示：无闪烁', () => {
  const { f, log, tr } = make();
  tr.start();
  f.tick(100);
  tr.end();
  f.tick(1000);
  assert.deepEqual(log, []);
  assert.equal(tr.pending, 0);
});

test('慢请求 150ms 后显示；结束时若已显示不足 300ms 则补足再隐藏', () => {
  const { f, log, tr } = make();
  tr.start();
  f.tick(150);
  assert.deepEqual(log, [true]);
  f.tick(50);
  tr.end(); // 显示了 50ms
  assert.equal(tr.visible, true);
  f.tick(249);
  assert.equal(tr.visible, true);
  f.tick(1);
  assert.deepEqual(log, [true, false]);
});

test('显示超过 minShow 后结束立即隐藏', () => {
  const { f, log, tr } = make();
  tr.start();
  f.tick(600);
  tr.end();
  assert.deepEqual(log, [true, false]);
});

test('并发请求：全部结束才隐藏', () => {
  const { f, log, tr } = make();
  tr.start();
  tr.start();
  f.tick(700);
  tr.end();
  assert.equal(tr.visible, true);
  tr.end();
  assert.deepEqual(log, [true, false]);
});

test('补足等待期间又来新请求：保持显示不闪', () => {
  const { f, log, tr } = make();
  tr.start();
  f.tick(160);
  tr.end(); // 等待补足
  tr.start();
  f.tick(1000);
  assert.deepEqual(log, [true]);
  tr.end();
  f.tick(1000);
  assert.deepEqual(log, [true, false]);
});

test('end 多调用不会出负数', () => {
  const { tr } = make();
  tr.end();
  tr.end();
  assert.equal(tr.pending, 0);
});
