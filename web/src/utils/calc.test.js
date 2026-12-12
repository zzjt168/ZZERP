import test from 'node:test';
import assert from 'node:assert/strict';
import { round2, round4, normDiscount, calcNetPrice, calcLineAmount, calcTotals, isValidLine } from './calc.js';

test('round2 抹掉浮点误差并四舍五入到分', () => {
  assert.equal(round2(1.005), 1.01);
  assert.equal(round2(2.675), 2.68);
  assert.equal(round2(0.1 + 0.2), 0.3);
  assert.equal(round2('12.345'), 12.35);
  assert.equal(round2(null), 0);
  assert.equal(round2('abc'), 0);
});

test('round4', () => {
  assert.equal(round4(1.23456), 1.2346);
  assert.equal(round4(0.1 + 0.2), 0.3);
});

test('normDiscount：>1 且 ≤100 视为百分数，非法回落 1', () => {
  assert.equal(normDiscount(0.9), 0.9);
  assert.equal(normDiscount(90), 0.9);
  assert.equal(normDiscount(1), 1);
  assert.equal(normDiscount(''), 1);
  assert.equal(normDiscount(null), 1);
  assert.equal(normDiscount(-1), 1);
  assert.equal(normDiscount('x'), 1);
  assert.equal(normDiscount(0), 0);
});

test('calcNetPrice：折后单价取整到分', () => {
  assert.equal(calcNetPrice(10, 1), 10);
  assert.equal(calcNetPrice(10.5, 0.9), 9.45);
  assert.equal(calcNetPrice(3.333, 0.5), 1.67);
});

test('calcLineAmount = 数量 × 单价（无折扣）', () => {
  assert.equal(calcLineAmount({ qty: 3, price: 12.5 }), 37.5);
  assert.equal(calcLineAmount({ qty: 0.1, price: 0.2 }), 0.02);
  assert.equal(calcLineAmount({ qty: 1000, price: 0.07 }), 70);
  assert.equal(calcLineAmount({ qty: '2', price: '3.1' }), 6.2);
});

test('calcLineAmount：折扣按折后单价（先取整到分）再乘数量；与旧壳 refreshDnLinesTotal 一致', () => {
  assert.equal(calcLineAmount({ qty: 10, price: 10.5, discount: 0.9 }), 94.5);
  assert.equal(calcLineAmount({ qty: 3, price: 3.333, discount: 0.5 }), 5.01);
  assert.equal(calcLineAmount({ qty: 2, price: 100, discount: 90 }), 180);
});

test('calcLineAmount：赠品、数量≤0、空入参记 0', () => {
  assert.equal(calcLineAmount({ qty: 5, price: 9, isGift: true }), 0);
  assert.equal(calcLineAmount({ qty: 0, price: 9 }), 0);
  assert.equal(calcLineAmount({ qty: -2, price: 9 }), 0);
  assert.equal(calcLineAmount(), 0);
  assert.equal(calcLineAmount({ qty: 2 }), 0);
});

test('isValidLine / calcTotals 只统计 选了商品 且 数量>0 的行', () => {
  const lines = [
    { sku: 'A', qty: 2, price: 10 },
    { sku: 'B', qty: 1.5, price: 3.33 },
    { sku: '', qty: 9, price: 9 },
    { sku: 'C', qty: 0, price: 9 },
    { sku: 'D', qty: 3, price: 5, isGift: true },
  ];
  assert.equal(isValidLine(lines[0]), true);
  assert.equal(isValidLine(lines[2]), false);
  assert.equal(isValidLine(lines[3]), false);
  assert.deepEqual(calcTotals(lines), { count: 3, totalQty: 6.5, totalAmt: 25 });
  assert.deepEqual(calcTotals([]), { count: 0, totalQty: 0, totalAmt: 0 });
  assert.deepEqual(calcTotals(null), { count: 0, totalQty: 0, totalAmt: 0 });
});

test('calcTotals：浮点累加不漂', () => {
  const lines = Array.from({ length: 10 }, () => ({ sku: 'X', qty: 1, price: 0.1 }));
  assert.equal(calcTotals(lines).totalAmt, 1);
});
