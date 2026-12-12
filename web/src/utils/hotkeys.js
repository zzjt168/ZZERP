// 全局快捷键：F1 新增 / F2 保存 / F5 刷新当前标签数据 / Esc 关闭。
// 各页面（或弹窗）登记一份 {键: 处理函数}，栈顶那份生效；栈顶没有对应键则什么都不做（不会漏给下层页面）。
// F1（浏览器帮助）与 F5（整页刷新）一律拦截。纯逻辑，DOM 探测函数由调用方注入，便于 node --test。

const KEYS = new Set(['F1', 'F2', 'F5', 'Escape']);
const stack = [];

/** 登记一份快捷键表，返回注销函数。modal=true 表示弹窗级：弹层打开时仍可响应 */
export function pushHotkeys(map, { modal = false } = {}) {
  const entry = { map, modal };
  stack.push(entry);
  return () => {
    const i = stack.indexOf(entry);
    if (i >= 0) stack.splice(i, 1);
  };
}

export const hotkeyDepth = () => stack.length;

/**
 * @returns 'handled' 处理函数执行了 | 'blocked' 只拦截了浏览器默认 | 'none' 没管
 * 处理函数返回 false 表示“我不处理”，不拦截默认行为。
 */
export function dispatchHotkey(e, { isPopupOpen = () => false, isModalOpen = () => false } = {}) {
  if (!e || !KEYS.has(e.key) || e.isComposing) return 'none';
  if (e.key !== 'F5' && (e.ctrlKey || e.altKey || e.metaKey)) return 'none';
  const top = stack[stack.length - 1];
  const handler = top && top.map[e.key];

  if (e.key === 'Escape') {
    // Esc 只给「当前页」用来取消/关闭；下拉、日期面板、对话框打开时让它们自己先关
    if (typeof handler !== 'function') return 'none';
    if (!top.modal && isPopupOpen()) return 'none';
    return run(handler, e);
  }
  if (typeof handler === 'function' && (top.modal || !isModalOpen())) return run(handler, e);
  if (e.key === 'F1' || e.key === 'F5') {
    e.preventDefault();
    return 'blocked';
  }
  return 'none';
}

function run(handler, e) {
  if (handler(e) === false) {
    // “我不处理”：F1/F5 仍要拦住浏览器默认（帮助页 / 整页刷新），其余放行
    if (e.key === 'F1' || e.key === 'F5') {
      e.preventDefault();
      return 'blocked';
    }
    return 'none';
  }
  e.preventDefault();
  return 'handled';
}

const POPUP_SEL = '.el-overlay, .el-select-dropdown, .el-picker-panel, .el-cascader__dropdown, .el-dropdown__popper';
const MODAL_SEL = '.el-overlay';
const visible = (el) => el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';

export const domPopupOpen = () => [...document.querySelectorAll(POPUP_SEL)].some(visible);
export const domModalOpen = () => [...document.querySelectorAll(MODAL_SEL)].some(visible);

/** 挂全局 keydown（捕获阶段：el-select 等会在冒泡前吞掉 Esc）。返回卸载函数 */
export function installHotkeys() {
  const onKey = (e) => dispatchHotkey(e, { isPopupOpen: domPopupOpen, isModalOpen: domModalOpen });
  window.addEventListener('keydown', onKey, true);
  return () => window.removeEventListener('keydown', onKey, true);
}
