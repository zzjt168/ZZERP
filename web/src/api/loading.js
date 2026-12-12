import { ref } from 'vue';
import { createLoadingTracker } from '@/utils/loading';

/** 全局顶部进度条是否可见：请求 >150ms 才亮，亮后至少 300ms */
export const loadingVisible = ref(false);
export const globalLoading = createLoadingTracker({ onChange: (v) => (loadingVisible.value = v) });
