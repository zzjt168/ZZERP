import { computed, reactive, ref } from 'vue';
import { sliceUpTo } from '../components/list/loadMore.js';
import { orderOf, pageOf, sortByProp } from '../utils/tableSort.js';

const NARROW_STEP = 20;

/**
 * 前端持有整批数据的列表：排序 + 宽屏翻页 / 窄屏「加载更多」。
 * source：过滤后的行（ref / computed）；wide：useIsWide()；getters：{ prop: row => 排序键 }（缺省取 row[prop]）
 */
export function useClientPage(source, wide, getters = {}) {
  const sort = reactive({ prop: '', order: '' });
  const page = ref(1);
  const pageSize = ref(50);
  const sorted = computed(() => sortByProp(source.value, sort.prop, sort.order, getters[sort.prop]));
  const rows = computed(() => (wide.value ? pageOf(sorted.value, page.value, pageSize.value) : sliceUpTo(sorted.value, page.value, NARROW_STEP)));
  const total = computed(() => source.value.length);
  return {
    sort,
    page,
    pageSize,
    sorted,
    rows,
    total,
    reset: () => (page.value = 1),
    onSort: ({ prop, order }) => {
      sort.prop = prop || '';
      sort.order = orderOf(order);
      page.value = 1;
    },
    onMore: () => (page.value += 1),
    onSize: (n) => {
      pageSize.value = n;
      page.value = 1;
    },
    /** 重新取数后，当前页超出末页时回到末页 */
    clamp: () => {
      const step = wide.value ? pageSize.value : NARROW_STEP;
      const pages = Math.max(1, Math.ceil(total.value / step));
      if (page.value > pages) page.value = pages;
    },
  };
}
