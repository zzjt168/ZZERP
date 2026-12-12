// 全局 loading 计数器：请求超过 delay 才显示（快请求不闪），显示后至少停留 minShow（慢请求结束不一闪而过）。
// 纯逻辑，计时器/时钟可注入，便于 node --test。

export function createLoadingTracker({
  delay = 150,
  minShow = 300,
  onChange = () => {},
  now = () => Date.now(),
  setTimer = (fn, ms) => setTimeout(fn, ms),
  clearTimer = (t) => clearTimeout(t),
} = {}) {
  let pending = 0;
  let visible = false;
  let showTimer = null;
  let hideTimer = null;
  let shownAt = 0;

  const set = (v) => {
    if (visible === v) return;
    visible = v;
    onChange(v);
  };

  function start() {
    pending += 1;
    if (hideTimer) {
      clearTimer(hideTimer);
      hideTimer = null;
    }
    if (!visible && !showTimer) {
      showTimer = setTimer(() => {
        showTimer = null;
        if (pending > 0) {
          shownAt = now();
          set(true);
        }
      }, delay);
    }
  }

  function end() {
    pending = Math.max(0, pending - 1);
    if (pending > 0) return;
    if (showTimer) {
      clearTimer(showTimer);
      showTimer = null;
      return;
    }
    if (!visible) return;
    const wait = minShow - (now() - shownAt);
    if (wait > 0) {
      hideTimer = setTimer(() => {
        hideTimer = null;
        if (pending === 0) set(false);
      }, wait);
    } else {
      set(false);
    }
  }

  return { start, end, get pending() { return pending; }, get visible() { return visible; } };
}
