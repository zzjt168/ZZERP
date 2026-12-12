import test from 'node:test';
import assert from 'node:assert/strict';
import { DRAFT_TTL_MS, decodeDraft, draftKey, encodeDraft, hasContent, pickDraft } from './orderDraft.js';

const blank = { partner: '', docDate: '2026-12-13', salesperson: '陈犇', warehouse: '默认仓', remark: '', lines: [{ sku: '', qty: 0, note: '' }] };
const filled = {
  ...blank,
  partner: '演示客户',
  lines: [{ productId: 3, sku: 'T-0001', name: '端子', unit: 'PCS', qty: 5, price: 0.5, note: '', _opts: [{ big: 1 }], _loading: true, boxQty: 52000 }],
};

test('draftKey 按单据类型 + 账号隔离', () => {
  assert.notEqual(draftKey('陈犇', 'so'), draftKey('陈犇', 'po'));
  assert.notEqual(draftKey('陈犇', 'so'), draftKey('李工', 'so'));
});

test('hasContent：默认日期 / 仓库不算内容；客户、商品、数量、备注算', () => {
  assert.equal(hasContent(blank), false);
  assert.equal(hasContent({ ...blank, partner: ' ' }), false);
  assert.equal(hasContent({ ...blank, partner: 'A' }), true);
  assert.equal(hasContent({ ...blank, remark: 'x' }), true);
  assert.equal(hasContent({ ...blank, lines: [{ sku: 'T', qty: 0, note: '' }] }), true);
  assert.equal(hasContent({ ...blank, lines: [{ sku: '', qty: 2, note: '' }] }), true);
});

test('pickDraft 去掉界面临时字段（_opts / _loading），保留整箱规格', () => {
  const d = pickDraft(filled);
  assert.equal(d.lines[0]._opts, undefined);
  assert.equal(d.lines[0]._loading, undefined);
  assert.equal(d.lines[0].boxQty, 52000);
  assert.equal(d.lines[0].sku, 'T-0001');
});

test('移仓单的调入仓库也进草稿', () => {
  const d = decodeDraft(encodeDraft({ ...filled, warehouseTo: '二仓' }, 1000), 2000);
  assert.equal(d.form.warehouseTo, '二仓');
});

test('encode → decode 往返；空白单不落草稿', () => {
  assert.equal(encodeDraft(blank), '');
  const raw = encodeDraft(filled, 1000);
  const d = decodeDraft(raw, 2000);
  assert.equal(d.savedAt, 1000);
  assert.equal(d.form.partner, '演示客户');
  assert.equal(d.form.lines[0].qty, 5);
});

test('decode：坏数据 / 版本不对 / 过期 / 无内容 → null', () => {
  assert.equal(decodeDraft(''), null);
  assert.equal(decodeDraft('{oops'), null);
  assert.equal(decodeDraft(JSON.stringify({ v: 2, savedAt: 1, form: filled })), null);
  const raw = encodeDraft(filled, 1000);
  assert.equal(decodeDraft(raw, 1000 + DRAFT_TTL_MS + 1), null);
  assert.equal(decodeDraft(JSON.stringify({ v: 1, savedAt: 1000, form: blank }), 2000), null);
});
