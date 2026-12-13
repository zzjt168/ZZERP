import { onActivated, onBeforeUnmount, onDeactivated, onMounted } from 'vue';

/** 页面可见（KeepAlive 激活、标签页在前台）时每 ms 毫秒轮询一次 fn；离开 / 隐藏即停；回到前台立刻补一次 */
export function usePoll(fn, ms) {
  let timer = null;
  let active = false;
  const tick = async () => {
    if (!active || (typeof document !== 'undefined' && document.hidden)) return;
    try {
      await fn();
    } catch (_) {
      /* 轮询失败静默，下一轮再试 */
    }
  };
  const start = () => {
    if (active) return;
    active = true;
    timer = setInterval(tick, ms);
  };
  const stop = () => {
    active = false;
    if (timer) clearInterval(timer);
    timer = null;
  };
  const onVis = () => {
    if (!document.hidden) tick();
  };
  onMounted(() => {
    start();
    document.addEventListener('visibilitychange', onVis);
  });
  onActivated(start);
  onDeactivated(stop);
  onBeforeUnmount(() => {
    stop();
    document.removeEventListener('visibilitychange', onVis);
  });
}
