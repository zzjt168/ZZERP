import test from 'node:test';
import assert from 'node:assert/strict';
import { buildPickerTags, filterOptions, pickAll, pickSummary, sanitizePicked, togglePick } from './pickSheet.js';

const opts = [
  { value: 'a', label: '默认仓' },
  { value: 'b', label: '东莞仓' },
  { value: 'c', label: '深圳仓' },
  { value: 'd', label: '半成品仓' },
];

test('togglePick 加入 / 移除，不改入参', () => {
  const s = ['a'];
  assert.deepEqual(togglePick(s, 'b'), ['a', 'b']);
  assert.deepEqual(togglePick(s, 'a'), []);
  assert.deepEqual(s, ['a']);
  assert.deepEqual(togglePick(undefined, 'x'), ['x']);
});

test('pickAll 只并入可见项', () => {
  assert.deepEqual(pickAll(['a'], filterOptions(opts, '仓')).sort(), ['a', 'b', 'c', 'd']);
  assert.deepEqual(pickAll([], filterOptions(opts, '深圳')), ['c']);
});

test('filterOptions 空词全部 / 忽略空白', () => {
  assert.equal(filterOptions(opts, '  ').length, 4);
  assert.deepEqual(filterOptions(opts, ' 东莞 ').map((o) => o.value), ['b']);
  assert.deepEqual(filterOptions(null, 'x'), []);
});

test('pickSummary：全部 / 单个名称 / 已选 N 个', () => {
  assert.equal(pickSummary(opts, []), '全部');
  assert.equal(pickSummary(opts, ['b']), '东莞仓');
  assert.equal(pickSummary(opts, ['b', 'c', 'd']), '已选 3 个');
  assert.equal(pickSummary(opts, ['zzz']), '已选 1 个');
});

test('buildPickerTags：无选中不出现；超过 3 个截断', () => {
  const pickers = [{ key: 'wh', label: '仓库', options: opts }];
  assert.deepEqual(buildPickerTags(pickers, { wh: [] }), []);
  assert.deepEqual(buildPickerTags(pickers, { wh: ['a', 'b'] }), [{ key: 'wh', label: '仓库', text: '默认仓、东莞仓' }]);
  assert.equal(buildPickerTags(pickers, { wh: ['a', 'b', 'c', 'd'] })[0].text, '默认仓、东莞仓、深圳仓 等 4 个');
});

test('sanitizePicked：丢弃失效值与重复', () => {
  const pickers = [{ key: 'wh', label: '仓库', options: opts }];
  assert.deepEqual(sanitizePicked(pickers, { wh: ['a', 'a', 'gone', 'c'] }), { wh: ['a', 'c'] });
  assert.deepEqual(sanitizePicked(pickers, null), { wh: [] });
  assert.deepEqual(sanitizePicked(pickers, { wh: 'bad' }), { wh: [] });
});
