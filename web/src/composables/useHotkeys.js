import { onActivated, onBeforeUnmount, onDeactivated, watch } from 'vue';
import { pushHotkeys } from '@/utils/hotkeys';

/**
 * 页面级：useHotkeys({ F1, F2, F5, Escape })，在标签激活期间生效（keep-alive 切走即注销）。
 * 弹窗级：useHotkeys({ F2 }, { modal: true, when: visibleRef })，弹窗显示期间生效，且压在页面之上。
 */
export function useHotkeys(map, { modal = false, when = null } = {}) {
  let off = null;
  const on = () => {
    if (!off) off = pushHotkeys(map, { modal });
  };
  const stop = () => {
    if (off) off();
    off = null;
  };
  if (when) {
    watch(when, (v) => (v ? on() : stop()), { immediate: true });
  } else {
    onActivated(on);
    onDeactivated(stop);
  }
  onBeforeUnmount(stop);
}
