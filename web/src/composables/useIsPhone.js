import { onBeforeUnmount, onMounted, ref } from 'vue';
import { PHONE_QUERY } from '@/components/list/cardModel';

/** 视口 <768（手机竖屏）为 true；平板 768–1023 仍是窄屏表格，但有地方放内联操作钮 */
export function useIsPhone() {
  const mq = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia(PHONE_QUERY) : null;
  const phone = ref(mq ? mq.matches : false);
  const sync = (e) => {
    phone.value = e.matches;
  };
  onMounted(() => {
    if (!mq) return;
    phone.value = mq.matches;
    mq.addEventListener('change', sync);
  });
  onBeforeUnmount(() => mq && mq.removeEventListener('change', sync));
  return phone;
}
