// 列表筛选记忆：按「账号 + 页面」存 localStorage，进页自动恢复。纯函数 + 可注入 storage，便于 node --test。
const PREFIX = 'zz.web.listFilter.v1';

export const memoryKey = (account, page) => `${PREFIX}:${account || '-'}:${page}`;

/** 全部字段都是空值（'' / null / [] / {}）即视为没有筛选 */
export function isEmptyFilter(v) {
  if (v == null || v === '') return true;
  if (Array.isArray(v)) return v.every(isEmptyFilter);
  if (typeof v === 'object') return Object.values(v).every(isEmptyFilter);
  return false;
}

const store = (s) => s || (typeof localStorage !== 'undefined' ? localStorage : null);

export function loadFilter(account, page, storage) {
  const s = store(storage);
  if (!s) return null;
  try {
    const v = JSON.parse(s.getItem(memoryKey(account, page)));
    return v && typeof v === 'object' && !Array.isArray(v) ? v : null;
  } catch (_) {
    return null;
  }
}

export function saveFilter(account, page, value, storage) {
  const s = store(storage);
  if (!s) return;
  try {
    if (isEmptyFilter(value)) s.removeItem(memoryKey(account, page));
    else s.setItem(memoryKey(account, page), JSON.stringify(value));
  } catch (_) {
    /* 隐私模式 / 配额满：记忆是锦上添花，静默放弃 */
  }
}
