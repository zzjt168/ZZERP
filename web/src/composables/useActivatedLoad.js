import { onActivated, onMounted } from 'vue';

/**
 * 进页 / 切回标签时取数。内层组件（如首页窄屏子组件）在 KeepAlive 已激活后才挂载时，onActivated 不会补触发，
 * 所以挂载时也跑一次；首次挂载伴随的那一次 activated（300ms 内）去重。
 */
export function useActivatedLoad(fn) {
  let mountedAt = 0;
  onMounted(() => {
    mountedAt = Date.now();
    fn();
  });
  onActivated(() => {
    if (Date.now() - mountedAt > 300) fn();
  });
}
