import test from 'node:test';
import assert from 'node:assert/strict';
import {
  loadTableConfig, saveTableConfig, clearTableConfig, resolveColumns, configurableList,
  moveColumn, toggleColumn, setColumnWidth, orderedProps, resetConfig, STORAGE_PREFIX,
} from './tableConfig.js';

const mem = () => {
  const m = new Map();
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), m };
};
const defs = [
  { prop: 'no', label: '单号', locked: 'left', width: 180 },
  { prop: 'date', label: '日期', width: 110 },
  { prop: 'remark', label: '备注', minWidth: 160 },
  { prop: 'amt', label: '金额', width: 120 },
  { prop: 'ops', label: '操作', locked: 'right', width: 200 },
];
const props = (cols) => cols.map((c) => c.prop);

test('默认：左锁 + 定义顺序 + 右锁', () => {
  assert.deepEqual(props(resolveColumns(defs, resetConfig())), ['no', 'date', 'remark', 'amt', 'ops']);
});

test('顺序：移动只作用于中间列，锁定列始终在两端', () => {
  let cfg = moveColumn(defs, resetConfig(), 'amt', -1);
  assert.deepEqual(props(resolveColumns(defs, cfg)), ['no', 'date', 'amt', 'remark', 'ops']);
  cfg = moveColumn(defs, cfg, 'amt', -5);
  assert.deepEqual(props(resolveColumns(defs, cfg)), ['no', 'date', 'amt', 'remark', 'ops']);
  cfg = moveColumn(defs, cfg, 'amt', -1);
  assert.deepEqual(props(resolveColumns(defs, cfg)), ['no', 'amt', 'date', 'remark', 'ops']);
  assert.equal(moveColumn(defs, cfg, 'no', 1), cfg); // 锁定列不可动
});

test('显隐：可隐藏中间列，锁定列恒显示，至少保留一列', () => {
  let cfg = toggleColumn(defs, resetConfig(), 'remark', false);
  assert.deepEqual(props(resolveColumns(defs, cfg)), ['no', 'date', 'amt', 'ops']);
  cfg = toggleColumn(defs, cfg, 'date', false);
  const same = toggleColumn(defs, cfg, 'amt', false); // 最后一个中间列不能再隐藏
  assert.equal(same, cfg);
  assert.deepEqual(props(resolveColumns(defs, cfg)), ['no', 'amt', 'ops']);
  cfg = toggleColumn(defs, cfg, 'remark', true);
  assert.deepEqual(props(resolveColumns(defs, cfg)), ['no', 'remark', 'amt', 'ops']);
  assert.deepEqual(configurableList(defs, cfg).map((x) => [x.prop, x.visible]), [['date', false], ['remark', true], ['amt', true]]);
});

test('列宽：覆盖定义宽度（minWidth 列拖过后变固定宽）；非法值忽略', () => {
  let cfg = setColumnWidth(resetConfig(), 'remark', 333.6);
  const cols = resolveColumns(defs, cfg);
  const r = cols.find((c) => c.prop === 'remark');
  assert.equal(r.width, 334);
  assert.equal(r.minWidth, undefined);
  assert.equal(setColumnWidth(cfg, 'remark', 10), cfg);
  assert.equal(setColumnWidth(cfg, 'remark', NaN), cfg);
  assert.equal(setColumnWidth(cfg, 'amt', 99999).widths.amt, 1200);
});

test('已保存配置里出现已不存在的列 / 新增列：忽略 / 追加', () => {
  const cfg = { order: ['gone', 'amt', 'date'], hidden: ['gone2'], widths: {} };
  assert.deepEqual(orderedProps(defs, cfg), ['amt', 'date', 'remark']);
  assert.deepEqual(props(resolveColumns(defs, cfg)), ['no', 'amt', 'date', 'remark', 'ops']);
});

test('localStorage 存取往返；损坏数据回落默认；widths 脏值过滤', () => {
  const st = mem();
  let cfg = toggleColumn(defs, moveColumn(defs, resetConfig(), 'amt', -2), 'remark', false);
  cfg = setColumnWidth(cfg, 'date', 150);
  saveTableConfig('so', cfg, st);
  assert.deepEqual(loadTableConfig('so', st), { order: ['amt', 'date', 'remark'], hidden: ['remark'], widths: { date: 150 } });
  st.setItem(STORAGE_PREFIX + 'bad', '{not json');
  assert.deepEqual(loadTableConfig('bad', st), resetConfig());
  st.setItem(STORAGE_PREFIX + 'weird', JSON.stringify({ order: [1, 'a'], hidden: 'x', widths: { a: 'wide', b: 5, c: 100 } }));
  assert.deepEqual(loadTableConfig('weird', st), { order: ['a'], hidden: [], widths: { c: 100 } });
  clearTableConfig('so', st);
  assert.deepEqual(loadTableConfig('so', st), resetConfig());
  assert.deepEqual(loadTableConfig('x', null), resetConfig());
});
