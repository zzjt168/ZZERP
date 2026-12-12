import test from 'node:test';
import assert from 'node:assert/strict';
import { RETURN_RATE_DEFAULTS, normalizeReturnRate, toReturnRatePayload, validateReturnRate } from './returnRate.js';

test('normalizeReturnRate：取 settings 三个字段，缺省用默认（0 / 5 / 空）', () => {
  assert.deepEqual(normalizeReturnRate({ ok: true, settings: { default_rate: 2.5, warn_rate: 8, note: 'x' } }), { defaultRate: 2.5, warnRate: 8, note: 'x' });
  assert.deepEqual(normalizeReturnRate({ ok: true, settings: {} }), RETURN_RATE_DEFAULTS);
  assert.deepEqual(normalizeReturnRate(null), RETURN_RATE_DEFAULTS);
  assert.equal(normalizeReturnRate({ settings: { default_rate: 0 } }).defaultRate, 0);
});

test('validateReturnRate：0 ~ 100 的百分比', () => {
  assert.equal(validateReturnRate({ defaultRate: 0, warnRate: 100 }).ok, true);
  assert.equal(validateReturnRate({ defaultRate: -1, warnRate: 5 }).ok, false);
  assert.equal(validateReturnRate({ defaultRate: 5, warnRate: 101 }).errors.warnRate.length > 0, true);
  assert.equal(validateReturnRate({ defaultRate: null, warnRate: 5 }).errors.defaultRate.length > 0, true);
});

test('toReturnRatePayload：两位小数 + 备注去空白', () => {
  assert.deepEqual(toReturnRatePayload({ defaultRate: 1.005, warnRate: '7.123', note: '  备注 ' }), { default_rate: 1, warn_rate: 7.12, note: '备注' });
});
