import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FONT_KEY, applyLevel, levelInfo, loadLevel, nextLevel, normalizeLevel, saveLevel } from './fontScale.js';

const fakeEl = () => {
  const style = {};
  const attrs = {};
  return {
    style: { setProperty: (k, v) => (style[k] = v) },
    setAttribute: (k, v) => (attrs[k] = v),
    style_: style,
    attrs_: attrs,
  };
};
const fakeStorage = (init = {}) => {
  const m = { ...init };
  return { getItem: (k) => (k in m ? m[k] : null), setItem: (k, v) => (m[k] = v), m };
};

test('normalizeLevel：非法值回标准', () => {
  assert.equal(normalizeLevel('large'), 'large');
  assert.equal(normalizeLevel('huge'), 'standard');
  assert.equal(normalizeLevel(null), 'standard');
});

test('applyLevel 写入 --font-scale / --font-base', () => {
  const el = fakeEl();
  assert.equal(applyLevel(el, 'standard'), 'standard');
  assert.equal(el.style_['--font-base'], '14px');
  assert.equal(applyLevel(el, 'large'), 'large');
  assert.equal(el.style_['--font-scale'], '1.15');
  assert.equal(el.style_['--font-base'], '16.1px');
  applyLevel(el, 'xlarge');
  assert.equal(el.style_['--font-base'], '18.2px');
  assert.equal(el.attrs_['data-font'], 'xlarge');
});

test('load/save：存取 localStorage，坏数据与抛错都回落', () => {
  const st = fakeStorage();
  assert.equal(loadLevel(st), 'standard');
  saveLevel(st, 'xlarge');
  assert.equal(st.m[FONT_KEY], 'xlarge');
  assert.equal(loadLevel(st), 'xlarge');
  assert.equal(loadLevel(fakeStorage({ [FONT_KEY]: 'zzz' })), 'standard');
  const bad = { getItem: () => { throw new Error('denied'); }, setItem: () => { throw new Error('denied'); } };
  assert.equal(loadLevel(bad), 'standard');
  assert.doesNotThrow(() => saveLevel(bad, 'large'));
  assert.equal(loadLevel(null), 'standard');
});

test('nextLevel 循环；levelInfo 缺省标准', () => {
  assert.equal(nextLevel('standard'), 'large');
  assert.equal(nextLevel('large'), 'xlarge');
  assert.equal(nextLevel('xlarge'), 'standard');
  assert.equal(levelInfo('x').scale, 1);
});
