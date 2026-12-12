// 列表多选的纯逻辑（可 node --test）：长按阈值、勾选切换。

/** 长按多长时间进入多选模式（毫秒）；手指移动超过 LONG_PRESS_MOVE_PX 视为滑动，取消长按 */
export const LONG_PRESS_MS = 450;
export const LONG_PRESS_MOVE_PX = 10;

/** 切换一个 key 的勾选状态，返回新数组（不改原数组） */
export function toggleKey(list, key) {
  const arr = Array.isArray(list) ? list : [];
  return arr.includes(key) ? arr.filter((k) => k !== key) : [...arr, key];
}
