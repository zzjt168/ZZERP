// ListFilterBar 的纯逻辑（可 node --test）：防抖、日期预设、标签点选。
import { getDateRange } from '../../utils/date.js';

export const SEARCH_DEBOUNCE_MS = 300;

/** 日期标签：全部 / 今天 / 近7天 / 本周 / 本月 / 本季 / 本年 / 自定义（自定义才露出日期选择器） */
export const DATE_OPTIONS = [
  { value: 'today', label: '今天' },
  { value: 'last_7_days', label: '近7天' },
  { value: 'this_week', label: '本周' },
  { value: 'this_month', label: '本月' },
  { value: 'this_quarter', label: '本季' },
  { value: 'this_year', label: '本年' },
  { value: 'custom', label: '自定义' },
];

/** 预设 → [from, to]；全部 / 自定义 / 未知返回 []（自定义的起止由页面另存） */
export function presetRange(preset, now = new Date()) {
  if (preset === 'custom') return [];
  const r = getDateRange(preset, now);
  return r ? [r.from, r.to] : [];
}

/** 再点一次已选中的标签等于取消（回到「全部」） */
export function toggleChip(current, value) {
  return current === value ? '' : value;
}

/**
 * 防抖器：call() 后 wait 毫秒无新调用才执行；flush() 立即执行并取消排队；cancel() 丢弃。
 * timers 可注入（测试用），默认全局 setTimeout / clearTimeout。
 */
export function createDebouncer(fn, wait = SEARCH_DEBOUNCE_MS, timers = { setTimeout: (f, ms) => setTimeout(f, ms), clearTimeout: (id) => clearTimeout(id) }) {
  let id = null;
  let lastArgs = [];
  const clear = () => {
    if (id != null) timers.clearTimeout(id);
    id = null;
  };
  return {
    call(...args) {
      lastArgs = args;
      clear();
      id = timers.setTimeout(() => {
        id = null;
        fn(...lastArgs);
      }, wait);
    },
    flush(...args) {
      const a = args.length ? args : lastArgs;
      clear();
      fn(...a);
    },
    cancel: clear,
    pending: () => id != null,
  };
}

/** 日期 / 自定义范围的回显文案：自定义有起止时显示「起 ~ 止」，否则取预设标签 */
export function describeOption(group, value, range = []) {
  if (group.custom && value === 'custom') return range && range.length === 2 && range[0] && range[1] ? `${range[0]} ~ ${range[1]}` : '自定义';
  const o = (group.options || []).find((x) => x.value === value);
  return o ? o.label : String(value);
}

/** 当前已生效的标签筛选 → 顶部回显标签 [{ key, label, text }]；未选（'' / 全部）的组不出现 */
export function buildGroupTags(groups, filters, range = []) {
  const out = [];
  for (const g of groups || []) {
    const v = (filters || {})[g.key];
    if (v) out.push({ key: g.key, label: g.label, text: describeOption(g, v, range) });
  }
  return out;
}

/** 自定义区间是否可提交：起止都有且起 ≤ 止（YYYY-MM-DD 字符串可直接比较） */
export function validRange(from, to) {
  return !!from && !!to && from <= to;
}

/** 从记忆里恢复选中：只认当前选项里还存在的值（选项改版 / 数据损坏时回到「全部」）；自定义区间需 YYYY-MM-DD 两端齐全 */
export function sanitizeSelection(groups, saved) {
  const filters = {};
  for (const g of groups || []) {
    const v = saved && saved.filters ? saved.filters[g.key] : '';
    filters[g.key] = (g.options || []).some((o) => o.value === v) ? v : '';
  }
  const r = saved && Array.isArray(saved.range) ? saved.range : [];
  const ok = r.length === 2 && r.every((d) => /^\d{4}-\d{2}-\d{2}$/.test(d)) && validRange(r[0], r[1]);
  const hasCustom = (groups || []).some((g) => g.custom && filters[g.key] === 'custom');
  return { filters, range: hasCustom && ok ? [r[0], r[1]] : [] };
}
