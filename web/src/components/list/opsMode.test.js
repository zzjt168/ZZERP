import test from 'node:test';
import assert from 'node:assert/strict';
import { OPS_SHEET_COL_WIDTH, PHONE_QUERY, opsMode } from './cardModel.js';

test('opsMode：宽屏 / 无操作列 → inline；手机 → sheet；平板窄屏 → sticky', () => {
  assert.equal(opsMode({ wide: true, phone: false, hasOps: true }), 'inline');
  assert.equal(opsMode({ wide: true, phone: true, hasOps: true }), 'inline');
  assert.equal(opsMode({ wide: false, phone: true, hasOps: false }), 'inline');
  assert.equal(opsMode({ wide: false, phone: true, hasOps: true }), 'sheet');
  assert.equal(opsMode({ wide: false, phone: false, hasOps: true }), 'sticky');
});

test('手机阈值 <768，操作钮列宽能容纳 44 宽的钮 + 两侧 8 内边距', () => {
  assert.equal(PHONE_QUERY, '(max-width: 767.98px)');
  assert.ok(OPS_SHEET_COL_WIDTH >= 44 + 2 * 8);
});
