// 字体大小三档：只改 :root 的 --font-scale / --font-base，其余字号、行高、控件高度都由 CSS 变量派生（styles/theme.css）。

export const FONT_KEY = 'zezong_font_level';
export const FONT_BASE_PX = 14;

export const FONT_LEVELS = [
  { value: 'standard', label: '标准', short: '标', scale: 1 },
  { value: 'large', label: '大', short: '大', scale: 1.15 },
  { value: 'xlarge', label: '特大', short: '特', scale: 1.3 },
];

export const DEFAULT_LEVEL = 'standard';

export function normalizeLevel(v) {
  return FONT_LEVELS.some((l) => l.value === v) ? v : DEFAULT_LEVEL;
}

export function levelInfo(v) {
  return FONT_LEVELS.find((l) => l.value === normalizeLevel(v));
}

/** 取值失败（隐私模式 / 被禁用）一律回落到标准档，不抛 */
export function loadLevel(storage) {
  try {
    return normalizeLevel(storage && storage.getItem(FONT_KEY));
  } catch (_) {
    return DEFAULT_LEVEL;
  }
}

export function saveLevel(storage, level) {
  try {
    storage.setItem(FONT_KEY, normalizeLevel(level));
  } catch (_) {
    /* 存不了也不影响本次会话生效 */
  }
}

/** 写入 el（通常是 document.documentElement）；返回规范化后的档位 */
export function applyLevel(el, level) {
  const info = levelInfo(level);
  el.style.setProperty('--font-scale', String(info.scale));
  el.style.setProperty('--font-base', `${+(FONT_BASE_PX * info.scale).toFixed(2)}px`);
  el.setAttribute('data-font', info.value);
  return info.value;
}

/** 下一档（顶栏快捷键循环用） */
export function nextLevel(level) {
  const i = FONT_LEVELS.findIndex((l) => l.value === normalizeLevel(level));
  return FONT_LEVELS[(i + 1) % FONT_LEVELS.length].value;
}
