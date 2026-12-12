// 窄屏「加载更多」：前端一次性持有的列表按 step 逐段露出；服务端分页的列表按已载入条数判断。

/** 已露出 page 段（每段 step 条）后，还剩多少条没露出 */
export function remaining(total, page, step) {
  return Math.max(0, (Number(total) || 0) - Math.max(1, Number(page) || 1) * Math.max(1, Number(step) || 1));
}

export function visibleCount(total, page, step) {
  return Math.min(Number(total) || 0, Math.max(1, Number(page) || 1) * Math.max(1, Number(step) || 1));
}

/** 前 page 段（累计）；rows 非数组返回 [] */
export function sliceUpTo(rows, page, step) {
  return Array.isArray(rows) ? rows.slice(0, visibleCount(rows.length, page, step)) : [];
}

/** 服务端分页追加：第 1 页覆盖，其后每页追加（按 key 去重，防翻页期间数据挪动出现重复卡） */
export function mergePage(prev, next, page, key = 'id') {
  if (page <= 1) return next;
  const seen = new Set(prev.map((r) => r[key]));
  return [...prev, ...next.filter((r) => !seen.has(r[key]))];
}
