// 后端字段防御：缺失/null/异常类型一律回落到安全默认值，页面不因脏数据崩溃（纯函数）。

/** 有限数字，否则 0（NaN / Infinity / 非数字串 / null / 对象都回落 0） */
export const toNum = (v) => {
  if (v == null || typeof v === 'object') return 0;
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
};

/** 字符串：null/undefined/对象/函数 → ''；数字/布尔 → String(v) */
export const toStr = (v) => {
  if (v == null) return '';
  const t = typeof v;
  return t === 'string' ? v : t === 'number' || t === 'boolean' ? String(v) : '';
};

export const asArray = (v) => (Array.isArray(v) ? v : []);
export const asObj = (v) => (v && typeof v === 'object' && !Array.isArray(v) ? v : {});
/** 数组里只留对象元素 */
export const objList = (v) => asArray(v).filter((x) => x && typeof x === 'object');
