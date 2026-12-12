import { test } from 'node:test';
import assert from 'node:assert/strict';
import { CARD_FIELD_MAX, DEFAULT_LIST_VIEW, buildCard, cellText, isWideWidth, normalizeListView, pickCardColumns, resolveMode } from './cardModel.js';

const cols = [
  { prop: 'docNo', label: '单据编号', card: 'title' },
  { prop: 'remark', label: '备注' },
  { prop: 'partner', label: '客户', card: 'sub' },
  { prop: 'amt', label: '金额', card: 'sub', align: 'right', formatter: (r) => r.amt.toFixed(2) },
  { prop: 'extra', label: '多余', card: 'sub' },
];

test('1024 为宽屏分界；窄屏默认表格，可切卡片，宽屏恒表格', () => {
  assert.equal(isWideWidth(1023), false);
  assert.equal(isWideWidth(1024), true);
  assert.equal(DEFAULT_LIST_VIEW, 'table');
  assert.equal(resolveMode('auto', false), 'table');
  assert.equal(resolveMode('auto', false, 'card'), 'card');
  assert.equal(resolveMode('auto', false, 'bogus'), 'table');
  assert.equal(resolveMode('auto', true, 'card'), 'table');
  assert.equal(normalizeListView('card'), 'card');
  assert.equal(normalizeListView(null), 'table');
  assert.equal(resolveMode('auto', true), 'table');
  assert.equal(resolveMode('card', true), 'card');
  assert.equal(resolveMode('table', false), 'table');
});

test('pickCardColumns：标题 + 副字段，总数不超过 3', () => {
  const { title, subs } = pickCardColumns(cols);
  assert.equal(title.prop, 'docNo');
  assert.deepEqual(subs.map((c) => c.prop), ['partner', 'amt']);
  assert.equal(1 + subs.length, CARD_FIELD_MAX);
});

test('pickCardColumns：没标 title 时取第一个 sub 当标题；空列配置不炸', () => {
  const { title, subs } = pickCardColumns([{ prop: 'a', card: 'sub' }, { prop: 'b', card: 'sub' }]);
  assert.equal(title.prop, 'a');
  assert.deepEqual(subs.map((c) => c.prop), ['b']);
  assert.deepEqual(pickCardColumns(undefined), { title: null, subs: [] });
});

test('cellText：formatter 优先，空值显示 —', () => {
  assert.equal(cellText(cols[3], { amt: 3 }), '3.00');
  assert.equal(cellText({ prop: 'x' }, { x: '' }), '—');
  assert.equal(cellText({ prop: 'x' }, { x: null }), '—');
  assert.equal(cellText({ prop: 'x' }, { x: 0 }), '0');
});

test('buildCard：状态 Tag 取 statusField + statusTone', () => {
  const row = { docNo: 'SO1', partner: '客户A', amt: 12, st: '已过账', phase: 'posted' };
  const card = buildCard(cols, row, { statusField: 'st', statusTone: (r) => ({ posted: 'warn' })[r.phase] });
  assert.equal(card.title, 'SO1');
  assert.deepEqual(card.subs.map((s) => [s.label, s.value]), [['客户', '客户A'], ['金额', '12.00']]);
  assert.deepEqual(card.status, { label: '已过账', tone: 'warn' });
});

test('buildCard：无状态值则不出 Tag；tone 缺省为 muted', () => {
  assert.equal(buildCard(cols, { docNo: 'A', partner: 'B', amt: 1 }, { statusField: 'st' }).status, null);
  assert.equal(buildCard(cols, { docNo: 'A', partner: 'B', amt: 1, st: '草稿' }, { statusField: 'st' }).status.tone, 'muted');
});
