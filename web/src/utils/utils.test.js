import test from 'node:test';
import assert from 'node:assert/strict';
import { fmtMoney, sumNum, escapeHtml, escAttr, getDateRange, fmtDocCreatedAt, fmtAttachSize } from './index.js';

test('fmtMoney', () => {
  assert.equal(fmtMoney(1234567.891), '1,234,567.89');
  assert.equal(fmtMoney(null), '0.00');
  assert.equal(fmtMoney('abc'), '0.00');
});

test('sumNum', () => {
  assert.equal(sumNum([{ a: 1 }, { a: '2.5' }, {}], 'a'), 3.5);
});

test('escapeHtml / escAttr', () => {
  assert.equal(escapeHtml('<a href="x">&\'</a>'), '&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;');
  assert.equal(escAttr('a"<b&'), 'a&quot;&lt;b&amp;');
  assert.equal(escapeHtml(undefined), '');
});

test('getDateRange', () => {
  const now = new Date(2026, 11, 12); // 周六
  assert.equal(getDateRange('all', now), null);
  assert.deepEqual(getDateRange('today', now), { from: '2026-12-12', to: '2026-12-12' });
  assert.deepEqual(getDateRange('yesterday', now), { from: '2026-12-11', to: '2026-12-11' });
  assert.deepEqual(getDateRange('this_week', now), { from: '2026-12-07', to: '2026-12-13' });
  assert.deepEqual(getDateRange('this_month', now), { from: '2026-12-01', to: '2026-12-12' });
  assert.deepEqual(getDateRange('this_quarter', now), { from: '2026-10-01', to: '2026-12-12' });
  assert.deepEqual(getDateRange('this_year', now), { from: '2026-01-01', to: '2026-12-12' });
  assert.equal(getDateRange('custom', now), null);
});

test('fmtDocCreatedAt / fmtAttachSize', () => {
  assert.equal(fmtDocCreatedAt({ created_at: '2026-12-12T10:59:00.123' }), '2026-12-12 10:59:00');
  assert.equal(fmtDocCreatedAt({}), '—');
  assert.equal(fmtAttachSize(512), '512B');
  assert.equal(fmtAttachSize(2048), '2.00KB');
  assert.equal(fmtAttachSize(3 * 1048576), '3.00MB');
});
