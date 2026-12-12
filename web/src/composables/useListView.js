import { ref } from 'vue';
import { LIST_VIEW_KEY, normalizeListView } from '../components/list/cardModel.js';

const read = () => {
  try {
    return normalizeListView(globalThis.localStorage && globalThis.localStorage.getItem(LIST_VIEW_KEY));
  } catch (_) {
    return normalizeListView();
  }
};

// 模块级共享：所有列表（含 keep-alive 里的其它标签）同步同一个窄屏形态
const view = ref(read());

/** 窄屏列表形态 'table' | 'card'，存本机浏览器 */
export function useListView() {
  const set = (v) => {
    view.value = normalizeListView(v);
    try {
      if (globalThis.localStorage) globalThis.localStorage.setItem(LIST_VIEW_KEY, view.value);
    } catch (_) {
      /* 隐私模式：只在本次会话有效 */
    }
  };
  return { view, set };
}
