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
