// 前端一次性持有整批数据的列表：排序 + 分页（纯函数，可 node --test）。
// 后端 /api/erp/partners、/api/erp/inventory 只有「全量」没有分页/排序参数，所以在前端做。
const collator = new Intl.Collator('zh-CN', { numeric: true });

/** 按 prop 排序（order: 'asc' | 'desc' | ''）；全是数字按数值，否则按中文拼音 / 自然序；稳定。不改原数组 */
export function sortByProp(rows, prop, order, get = (r) => r[prop]) {
  if (!Array.isArray(rows) || !prop || (order !== 'asc' && order !== 'desc')) return rows;
  const dir = order === 'desc' ? -1 : 1;
  const keyed = rows.map((r, i) => ({ r, i, k: get(r) }));
  const numeric = keyed.length > 0 && keyed.every((x) => typeof x.k === 'number');
  keyed.sort((a, b) => {
    const c = numeric ? a.k - b.k : collator.compare(String(a.k ?? ''), String(b.k ?? ''));
    return c * dir || a.i - b.i;
  });
  return keyed.map((x) => x.r);
}

export function pageOf(rows, page, pageSize) {
  if (!Array.isArray(rows)) return [];
  const size = Math.max(1, Number(pageSize) || 50);
  const p = Math.max(1, Number(page) || 1);
  return rows.slice((p - 1) * size, p * size);
}

/** el-table sort-change 的 order → 'asc' | 'desc' | '' */
export const orderOf = (o) => (o === 'ascending' ? 'asc' : o === 'descending' ? 'desc' : '');

/** 关键字（空格分隔多词，全部命中）在若干字段里模糊匹配，大小写不敏感 */
export function matchKeyword(row, keyword, fields) {
  const words = String(keyword || '').toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return true;
  const hay = fields.map((f) => String(typeof f === 'function' ? f(row) : row[f] ?? '').toLowerCase()).join('\n');
  return words.every((w) => hay.includes(w));
}
