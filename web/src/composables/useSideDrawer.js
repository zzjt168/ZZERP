import { ref } from 'vue';

/** 窄屏侧栏抽屉的开关：壳层 Layout 与自带页头的首页（三条杠）共用同一份状态 */
const open = ref(false);

export function useSideDrawer() {
  return {
    open,
    show: () => (open.value = true),
    close: () => (open.value = false),
    toggle: () => (open.value = !open.value),
  };
}
