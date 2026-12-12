// 单据金额计算纯函数（口径同旧 gjp_web.js refreshDnLinesTotal：折后单价与行金额均按分取整）

const num = (v) => {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
};

/** 四舍五入到分；先 toPrecision(15) 抹掉 1.005*100=100.49999… 这类浮点误差 */
export function round2(v) {
  return Math.round(Number((num(v) * 100).toPrecision(15))) / 100;
}

/** 数量保留 4 位小数（后端 REAL，旧壳 toLocaleString 同口径） */
export function round4(v) {
  return Math.round(Number((num(v) * 10000).toPrecision(15))) / 10000;
}

/** 折扣：旧壳约定 >1 且 ≤100 视为百分数（90 → 0.9）；非法/负数回落 1 */
export function normDiscount(v) {
  if (v == null || v === '') return 1;
  let d = Number(v);
  if (!(d >= 0)) return 1;
  if (d > 1 && d <= 100) d /= 100;
  return d;
}

/** 折后单价 = 单价 × 折扣，取整到分 */
export function calcNetPrice(price, discount = 1) {
  return round2(num(price) * normDiscount(discount));
}

/** 行金额 = 数量 × 折后单价（折扣缺省 1 即 数量×单价）；赠品、数量≤0 记 0 */
export function calcLineAmount({ qty, price, discount = 1, isGift = false } = {}) {
  const q = num(qty);
  if (isGift || !(q > 0)) return 0;
  return round2(q * calcNetPrice(price, discount));
}

/** 单行是否算有效明细：选了商品且数量 > 0 */
/**
 * mode：false 数量 > 0；true（库存调整单）数量 ≠ 0（可负）；'count'（盘点单）实盘数量 ≥ 0 且**必须填了**（null / 空 = 还没盘，不算；填 0 = 盘到没有了）
 */
export function isValidLine(line, mode = false) {
  if (!line || !String(line.sku || '').trim()) return false;
  if (mode === 'count') return line.qty != null && line.qty !== '' && Number.isFinite(Number(line.qty)) && Number(line.qty) >= 0;
  return mode ? num(line.qty) !== 0 : num(line.qty) > 0;
}

/** 汇总：只统计有效明细行 */
export function calcTotals(lines, mode = false) {
  let qty = 0;
  let amt = 0;
  let count = 0;
  for (const l of lines || []) {
    if (!isValidLine(l, mode)) continue;
    count += 1;
    qty += num(l.qty);
    amt += calcLineAmount(l);
  }
  return { count, totalQty: round4(qty), totalAmt: round2(amt) };
}
