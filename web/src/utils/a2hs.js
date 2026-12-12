// 「添加到主屏幕」引导：纯函数（可 node --test）+ 一个模块级的安装事件缓存。
// 只在手机 / 平板窄屏、还没装成 App（非 standalone）时出现；用户点「知道了」后 14 天内不再弹。

export const A2HS_KEY = 'zz:a2hs-dismissed';
export const A2HS_SNOOZE_MS = 14 * 24 * 3600 * 1000;

/** 'ios' | 'android' | 'other'（iPadOS 13+ 的 UA 伪装成 Mac，靠 maxTouchPoints 识别） */
export function detectPlatform(ua = '', maxTouchPoints = 0) {
  const s = String(ua);
  if (/iPhone|iPad|iPod/i.test(s)) return 'ios';
  if (/Macintosh/i.test(s) && maxTouchPoints > 1) return 'ios';
  if (/Android/i.test(s)) return 'android';
  return 'other';
}

/** 是否已经是「从主屏幕图标打开」的独立窗口 */
export function isStandalone(win = globalThis.window) {
  if (!win) return false;
  try {
    if (win.navigator && win.navigator.standalone === true) return true;
    return !!(win.matchMedia && win.matchMedia('(display-mode: standalone)').matches);
  } catch (_) {
    return false;
  }
}

/** 要不要弹引导：窄屏 + 非独立窗口 + 不在免打扰期 */
export function shouldShowGuide({ narrow, standalone, dismissedAt = 0, now = Date.now() }) {
  if (!narrow || standalone) return false;
  const t = Number(dismissedAt) || 0;
  return !(t && now - t < A2HS_SNOOZE_MS);
}

/** 按平台给步骤文案（iOS Safari 没有安装弹窗，只能手动：分享 → 添加到主屏幕） */
export function guideSteps(platform, canPrompt = false) {
  if (platform === 'ios') return ['用 Safari 打开本页', '点底部工具栏的「分享」按钮', '选「添加到主屏幕」，再点「添加」'];
  if (platform === 'android') {
    return canPrompt ? ['点下面的「添加到主屏幕」，按提示确认'] : ['点浏览器右上角「⋮」菜单', '选「添加到主屏幕」或「安装应用」'];
  }
  return ['在浏览器菜单里选「添加到主屏幕」或「安装应用」'];
}

const ls = () => {
  try {
    return globalThis.localStorage || null;
  } catch (_) {
    return null;
  }
};
export const readDismissed = () => Number((ls() && ls().getItem(A2HS_KEY)) || 0) || 0;
export function writeDismissed(now = Date.now()) {
  try {
    if (ls()) ls().setItem(A2HS_KEY, String(now));
  } catch (_) {
    /* 隐私模式：本次会话内不再弹由调用方的内存状态保证 */
  }
}

/* Chromium 的 beforeinstallprompt 只触发一次，必须在应用启动时就接住 */
let deferred = null;
const listeners = new Set();
export function initInstallPrompt(win = globalThis.window) {
  if (!win || !win.addEventListener) return;
  win.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferred = e;
    listeners.forEach((fn) => fn(true));
  });
  win.addEventListener('appinstalled', () => {
    deferred = null;
    listeners.forEach((fn) => fn(false));
  });
}
export const canPrompt = () => !!deferred;
export const onPromptChange = (fn) => {
  listeners.add(fn);
  return () => listeners.delete(fn);
};
/** 触发系统安装弹窗；返回 'accepted' | 'dismissed' | 'unavailable' */
export async function promptInstall() {
  if (!deferred) return 'unavailable';
  const e = deferred;
  deferred = null;
  listeners.forEach((fn) => fn(false));
  try {
    await e.prompt();
    const r = await e.userChoice;
    return r && r.outcome === 'accepted' ? 'accepted' : 'dismissed';
  } catch (_) {
    return 'unavailable';
  }
}
