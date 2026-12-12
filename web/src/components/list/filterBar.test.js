import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DATE_OPTIONS, SEARCH_DEBOUNCE_MS, buildGroupTags, createDebouncer, describeOption, presetRange, sanitizeSelection, toggleChip, validRange } from './filterBar.js';

// 手动时钟，不依赖真实计时
const fakeTimers = () => {
  let now = 0;
  let seq = 0;
  const q = new Map();
  return {
    setTimeout: (fn, ms) => (q.set(++seq, { fn, at: now + ms }), seq),
    clearTimeout: (id) => q.delete(id),
    tick(ms) {
      now += ms;
      for (const [id, t] of [...q]) if (t.at <= now) { q.delete(id); t.fn(); }
    },
  };
};

test('防抖 300ms：连续输入只触发最后一次', () => {
  const t = fakeTimers();
  const got = [];
  const d = createDebouncer((v) => got.push(v), SEARCH_DEBOUNCE_MS, t);
  d.call('a');
  t.tick(200);
  d.call('ab');
  t.tick(299);
  assert.deepEqual(got, []);
  t.tick(1);
  assert.deepEqual(got, ['ab']);
  assert.equal(d.pending(), false);
});

test('flush 立即执行并取消排队；cancel 丢弃', () => {
  const t = fakeTimers();
  const got = [];
  const d = createDebouncer((v) => got.push(v), 300, t);
  d.call('x');
  d.flush();
  t.tick(1000);
  assert.deepEqual(got, ['x']);
  d.call('y');
  d.cancel();
  t.tick(1000);
  assert.deepEqual(got, ['x']);
  d.flush('z');
  assert.deepEqual(got, ['x', 'z']);
});

test('presetRange：今天 / 本周 / 本月；全部与自定义为空', () => {
  const now = new Date(2026, 11, 12); // 2026-12-12 周六
  assert.deepEqual(presetRange('today', now), ['2026-12-12', '2026-12-12']);
  assert.deepEqual(presetRange('this_week', now), ['2026-12-07', '2026-12-13']);
  assert.deepEqual(presetRange('this_month', now), ['2026-12-01', '2026-12-12']);
  assert.deepEqual(presetRange('last_7_days', now), ['2026-12-06', '2026-12-12']);
  assert.deepEqual(presetRange('this_quarter', now), ['2026-10-01', '2026-12-12']);
  assert.deepEqual(presetRange('this_year', now), ['2026-01-01', '2026-12-12']);
  assert.deepEqual(presetRange('', now), []);
  assert.deepEqual(presetRange('custom', now), []);
});

test('toggleChip：再点取消；DATE_OPTIONS 含自定义', () => {
  assert.equal(toggleChip('today', 'today'), '');
  assert.equal(toggleChip('today', 'this_week'), 'this_week');
  assert.deepEqual(DATE_OPTIONS.map((o) => o.label), ['今天', '近7天', '本周', '本月', '本季', '本年', '自定义']);
});

const GROUPS = [
  { key: 'date', label: '日期', options: DATE_OPTIONS, custom: true },
  { key: 'status', label: '状态', options: [{ value: 'draft', label: '草稿' }, { value: 'posted', label: '已审核' }] },
];

test('回显标签：只列已选，自定义显示起止', () => {
  assert.deepEqual(buildGroupTags(GROUPS, { date: '', status: '' }), []);
  assert.deepEqual(buildGroupTags(GROUPS, { date: 'this_quarter', status: 'draft' }), [
    { key: 'date', label: '日期', text: '本季' },
    { key: 'status', label: '状态', text: '草稿' },
  ]);
  assert.equal(buildGroupTags(GROUPS, { date: 'custom' }, ['2026-01-01', '2026-02-01'])[0].text, '2026-01-01 ~ 2026-02-01');
  assert.equal(describeOption(GROUPS[0], 'custom', []), '自定义');
  assert.deepEqual(buildGroupTags([], {}), []);
});

test('自定义区间校验：起止齐全且起 ≤ 止', () => {
  assert.equal(validRange('2026-01-01', '2026-01-01'), true);
  assert.equal(validRange('2026-01-02', '2026-01-01'), false);
  assert.equal(validRange('', '2026-01-01'), false);
});

test('记忆恢复：丢弃失效选项；自定义区间要齐全合法', () => {
  assert.deepEqual(sanitizeSelection(GROUPS, { filters: { date: 'this_year', status: 'gone' } }), { filters: { date: 'this_year', status: '' }, range: [] });
  assert.deepEqual(
    sanitizeSelection(GROUPS, { filters: { date: 'custom', status: 'draft' }, range: ['2026-01-01', '2026-02-01'] }),
    { filters: { date: 'custom', status: 'draft' }, range: ['2026-01-01', '2026-02-01'] },
  );
  assert.deepEqual(sanitizeSelection(GROUPS, { filters: { date: 'custom' }, range: ['2026-02-01', '2026-01-01'] }).range, []);
  assert.deepEqual(sanitizeSelection(GROUPS, { filters: { date: 'today' }, range: ['2026-01-01', '2026-02-01'] }).range, []);
  assert.deepEqual(sanitizeSelection(GROUPS, null), { filters: { date: '', status: '' }, range: [] });
});
