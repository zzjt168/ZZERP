import { onBeforeUnmount, onMounted, ref } from 'vue';
import { WIDE_QUERY } from '@/components/list/cardModel';

/** 视口 ≥1024 为 true；响应窗口缩放 / 横竖屏切换 */
export function useIsWide() {
  const mq = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia(WIDE_QUERY) : null;
  const wide = ref(mq ? mq.matches : true);
  const sync = (e) => {
    wide.value = e.matches;
  };
  onMounted(() => {
    if (!mq) return;
    wide.value = mq.matches;
    mq.addEventListener('change', sync);
  });
  onBeforeUnmount(() => mq && mq.removeEventListener('change', sync));
  return wide;
}
