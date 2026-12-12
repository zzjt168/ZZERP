<script setup>
// 触控优先列表：视口 ≥1024 用表格（BaseTable，对标管家婆 B/S），<1024 用卡片流（按手指设计）。
// 两种形态都只「展示 + 点进详情」，不做单元格内联编辑；编辑走路由详情页或弹窗。
// 表格形态原样透传 BaseTable 的 props / attrs / `col-<prop>` 插槽；卡片只取列上标了 card 的字段。
import { computed } from 'vue';
import BaseTable from '@/components/BaseTable.vue';
import StatusTag from '@/components/StatusTag.vue';
import { useIsWide } from '@/composables/useIsWide';
import { buildCard, resolveMode } from './cardModel';

defineOptions({ inheritAttrs: false });

const props = defineProps({
  /** BaseTable 列定义 + { card: 'title'|'sub', formatter(row) }；卡片用 formatter 取显示值 */
  columns: { type: Array, required: true },
  data: { type: Array, default: () => [] },
  loading: Boolean,
  rowKey: { type: String, default: 'id' },
  tableKey: { type: String, required: true },
  selection: Boolean,
  /** 行上状态文案字段；卡片右上角 Tag 取它 */
  statusField: { type: String, default: '' },
  /** row → tone（success / warn / info / muted） */
  statusTone: { type: Function, default: null },
  mode: { type: String, default: 'auto' },
  emptyText: { type: String, default: '暂无数据' },
  /** 表格形态单击整行触发 row-click；false 时只发 row-dblclick（沿用旧交互） */
  tableClick: { type: Boolean, default: true },
});
const emit = defineEmits(['row-click', 'row-dblclick', 'sort-change']);

const wide = useIsWide();
const current = computed(() => resolveMode(props.mode, wide.value));
const cards = computed(() =>
  props.data.map((row) => ({ row, key: row[props.rowKey], ...buildCard(props.columns, row, props) })),
);

// 滚动防误点：卡片流刚滚动完的 --zz-scroll-guard-ms 内忽略点击
const GUARD_MS = 120;
let lastScroll = 0;
const onScroll = () => {
  lastScroll = Date.now();
};
function onCard(row) {
  if (Date.now() - lastScroll < GUARD_MS) return;
  emit('row-click', row);
}

function onTableRow(row, column, event) {
  if (!props.tableClick) return;
  if (column.type === 'selection' || (event && event.target.closest('.col-ops'))) return;
  emit('row-click', row);
}
</script>

<template>
  <div class="zz-applist" :class="`is-${current}`" :data-mode="current">
    <BaseTable
      v-if="current === 'table'"
      v-bind="$attrs"
      :table-key="tableKey"
      :columns="columns"
      :data="data"
      :loading="loading"
      :row-key="rowKey"
      :selection="selection"
      :empty-text="emptyText"
      :row-style="{ height: 'var(--row-h)', cursor: tableClick ? 'pointer' : 'default' }"
      @row-click="onTableRow"
      @row-dblclick="(row) => emit('row-dblclick', row)"
      @sort-change="(e) => emit('sort-change', e)"
    >
      <template v-for="(_, name) in $slots" #[name]="scope">
        <slot :name="name" v-bind="scope || {}" />
      </template>
    </BaseTable>

    <div v-else v-loading="loading" class="zz-applist-cards" @scroll.passive="onScroll">
      <div v-if="!cards.length && !loading" class="zz-card-empty">{{ emptyText }}</div>
      <div
        v-for="c in cards"
        :key="c.key"
        class="zz-card"
        role="button"
        tabindex="0"
        @click="onCard(c.row)"
        @keydown.enter.prevent="emit('row-click', c.row)"
      >
        <div class="zz-card-head">
          <span class="zz-card-title">{{ c.title }}</span>
          <StatusTag v-if="c.status" :label="c.status.label" :tone="c.status.tone" />
        </div>
        <div class="zz-card-subs">
          <div v-for="s in c.subs" :key="s.key" class="zz-card-sub">
            <span class="zz-card-label">{{ s.label }}</span>
            <span class="zz-card-value">{{ s.value }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.zz-applist { flex: 1; min-height: 0; min-width: 0; display: flex; flex-direction: column; }
.zz-applist-cards {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-12);
  padding: var(--zz-space-12);
  background: var(--zz-page-bg);
}
.zz-card {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: var(--zz-space-8);
  min-height: var(--zz-tap-min);
  padding: var(--zz-space-12);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 4px;
  cursor: pointer;
  touch-action: manipulation;
  user-select: none;
  transition: background var(--zz-tap-feedback-ms) ease;
}
.zz-card:active { background: var(--zz-tap-active-bg); }
.zz-card:focus-visible { outline: 2px solid var(--zz-primary); outline-offset: -2px; }
.zz-card-head { display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-8); min-height: 28px; }
.zz-card-title { flex: 1; min-width: 0; font-size: var(--zz-fs-16); font-weight: 600; color: var(--zz-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.zz-card-subs { display: flex; flex-wrap: wrap; justify-content: space-between; gap: var(--zz-space-4) var(--zz-space-16); }
.zz-card-sub { display: flex; align-items: baseline; gap: var(--zz-space-8); min-width: 0; font-size: var(--zz-fs-14); }
.zz-card-label { color: var(--zz-text-secondary); font-size: var(--zz-fs-13); white-space: nowrap; }
.zz-card-value { color: var(--zz-text); font-variant-numeric: tabular-nums; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.zz-card-empty { padding: var(--zz-space-24); text-align: center; color: var(--zz-text-secondary); font-size: var(--zz-fs-14); }
</style>
