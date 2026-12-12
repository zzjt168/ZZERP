<script setup>
// 列表三种形态：≥1024 桌面表格（BaseTable，对标管家婆 B/S）；<1024 默认「触控表格」（管家婆手机同款：可横向左滑，
// 首列组 齿轮序号 + 勾选 左冻结），也可切「卡片流」（按手指设计，偏好存本机）。
// 都只「展示 + 点进详情」，不做单元格内联编辑；编辑走路由详情页或弹窗。
// 表格形态原样透传 BaseTable 的 props / attrs / `col-<prop>` 插槽；卡片只取列上标了 card 的字段。
import { computed, onBeforeUnmount, ref, useSlots, watch } from 'vue';
import BaseTable from '@/components/BaseTable.vue';
import StatusTag from '@/components/StatusTag.vue';
import RowActionSheet from './RowActionSheet.vue';
import { useIsWide } from '@/composables/useIsWide';
import { useIsPhone } from '@/composables/useIsPhone';
import { useListView } from '@/composables/useListView';
import { OPS_SHEET_COL_WIDTH, buildCard, opsMode, resolveMode } from './cardModel';
import { LONG_PRESS_MOVE_PX, LONG_PRESS_MS, toggleKey } from './selection';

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
  /** 窄屏表格冻结序号列的起始偏移（分页时由页面给；窄屏「加载更多」是累加的，通常 0） */
  indexOffset: { type: Number, default: 0 },
});
const emit = defineEmits(['row-click', 'row-dblclick', 'sort-change', 'selection-change']);

const wide = useIsWide();
const phone = useIsPhone();
const slots = useSlots();
const { view: narrowView, set: setView } = useListView();
const current = computed(() => resolveMode(props.mode, wide.value, narrowView.value));
const switchable = computed(() => props.mode === 'auto' && !wide.value);

// 操作列：宽屏原样；平板窄屏内联块状钮 + 右 sticky；手机窄屏只留一个「操作」钮，点开底部面板（面板里渲染同一份 col-ops 插槽）
const ops = computed(() => opsMode({ wide: wide.value, phone: phone.value, hasOps: !!slots['col-ops'] }));
const tableColumns = computed(() =>
  ops.value === 'sheet' ? props.columns.map((c) => (c.className === 'col-ops' ? { ...c, width: OPS_SHEET_COL_WIDTH, minWidth: undefined } : c)) : props.columns,
);
const fwdSlots = computed(() => Object.keys(slots).filter((n) => !(ops.value === 'sheet' && n === 'col-ops')));
const sheet = ref({ open: false, row: null, index: 0 });
const openSheet = (row, index) => (sheet.value = { open: true, row, index });
const sheetTitle = computed(() => (sheet.value.row ? buildCard(props.columns, sheet.value.row, props).title : ''));
const cards = computed(() =>
  props.data.map((row, index) => ({ row, index, key: row[props.rowKey], ...buildCard(props.columns, row, props) })),
);

// 滚动防误点：卡片流刚滚动完的 --zz-scroll-guard-ms 内忽略点击
const GUARD_MS = 120;
let lastScroll = 0;
const onScroll = () => {
  lastScroll = Date.now();
  cancelPress();
};

// 多选：表格用 el-table 勾选列；卡片长按进入多选模式（点卡切换勾选），批量条两种形态共用
const bt = ref(null);
const tableSel = ref([]);
const cardSel = ref([]);
const multi = ref(false);
const selectedRows = computed(() => {
  if (current.value === 'table') return tableSel.value;
  const keys = new Set(cardSel.value);
  return props.data.filter((r) => keys.has(r[props.rowKey]));
});
watch(selectedRows, (rows) => emit('selection-change', rows));
watch(current, () => clearSelection());
watch(
  () => props.data,
  () => {
    const keys = new Set(props.data.map((r) => r[props.rowKey]));
    cardSel.value = cardSel.value.filter((k) => keys.has(k));
    if (!cardSel.value.length) multi.value = false;
  },
);
const isChecked = (key) => cardSel.value.includes(key);
function clearSelection() {
  cardSel.value = [];
  multi.value = false;
  if (bt.value) bt.value.clearSelection();
}
function selectAllCards() {
  cardSel.value = props.data.map((r) => r[props.rowKey]);
}
defineExpose({ clearSelection });

let pressTimer = null;
let pressStart = null;
let pressed = false;
function cancelPress() {
  if (pressTimer) clearTimeout(pressTimer);
  pressTimer = null;
  pressStart = null;
}
onBeforeUnmount(cancelPress);
function onPressStart(e, row) {
  pressed = false;
  if (!props.selection || (e.pointerType === 'mouse' && e.button !== 0)) return;
  if (e.target.closest('.zz-card-ops')) return;
  pressStart = { x: e.clientX, y: e.clientY };
  pressTimer = setTimeout(() => {
    pressTimer = null;
    pressed = true;
    multi.value = true;
    if (!isChecked(row[props.rowKey])) cardSel.value = [...cardSel.value, row[props.rowKey]];
    if (navigator.vibrate) navigator.vibrate(10);
  }, LONG_PRESS_MS);
}
function onPressMove(e) {
  if (!pressStart) return;
  if (Math.hypot(e.clientX - pressStart.x, e.clientY - pressStart.y) > LONG_PRESS_MOVE_PX) cancelPress();
}
function onCard(row) {
  if (pressed) {
    pressed = false;
    return;
  }
  if (Date.now() - lastScroll < GUARD_MS) return;
  if (multi.value) {
    cardSel.value = toggleKey(cardSel.value, row[props.rowKey]);
    if (!cardSel.value.length) multi.value = false;
    return;
  }
  emit('row-click', row);
}

function onTableRow(row, column, event) {
  if (column.type === 'selection') {
    // 整个勾选格都可点；点到复选框本身时 el-checkbox 已自己切换，避免二次切换
    if (event && event.target.closest('.el-checkbox')) return;
    if (bt.value) bt.value.toggleRowSelection(row);
    return;
  }
  if (!props.tableClick) return;
  if (event && event.target.closest('.col-ops')) return;
  emit('row-click', row);
}
</script>

<template>
  <div class="zz-applist" :class="[`is-${current}`, { 'is-click': tableClick, 'is-touch-table': current === 'table' && !wide }]" :data-mode="current">
    <div v-if="switchable" class="zz-viewbar">
      <span class="zz-viewbar-hint">{{ current === 'table' ? '左右滑动查看更多列' : '长按卡片可多选' }}</span>
      <span class="zz-seg" role="group" aria-label="列表形态">
        <button type="button" class="zz-seg-btn zz-hit" :class="{ 'is-on': current === 'table' }" :aria-pressed="current === 'table'" data-view="table" @click="setView('table')">表格</button>
        <button type="button" class="zz-seg-btn zz-hit" :class="{ 'is-on': current === 'card' }" :aria-pressed="current === 'card'" data-view="card" @click="setView('card')">卡片</button>
      </span>
    </div>
    <div v-if="selectedRows.length" class="zz-batch" role="toolbar" aria-label="批量操作">
      <span class="zz-batch-n">已选 {{ selectedRows.length }} 项</span>
      <slot name="batch" :rows="selectedRows" />
      <button v-if="current === 'card' && selectedRows.length < data.length" type="button" class="zz-batch-btn" @click="selectAllCards">全选</button>
      <button type="button" class="zz-batch-btn" @click="clearSelection">取消</button>
    </div>
    <BaseTable
      v-if="current === 'table'"
      ref="bt"
      v-bind="$attrs"
      :table-key="tableKey"
      :columns="tableColumns"
      :data="data"
      :loading="loading"
      :row-key="rowKey"
      :selection="selection"
      :empty-text="emptyText"
      :frozen="!wide"
      :index-offset="indexOffset"
      @row-click="onTableRow"
      @selection-change="(rows) => (tableSel = rows)"
      @row-dblclick="(row) => emit('row-dblclick', row)"
      @sort-change="(e) => emit('sort-change', e)"
    >
      <template v-for="name in fwdSlots" :key="name" #[name]="scope">
        <slot :name="name" v-bind="scope || {}" />
      </template>
      <template v-if="ops === 'sheet'" #col-ops="{ row, $index }">
        <el-button class="zz-op zz-ops-open" plain type="primary" @click.stop="openSheet(row, $index)">操作</el-button>
      </template>
    </BaseTable>

    <div v-else v-loading="loading" class="zz-applist-cards" @scroll.passive="onScroll">
      <div v-if="!cards.length && !loading" class="zz-card-empty">{{ emptyText }}</div>
      <div
        v-for="c in cards"
        :key="c.key"
        class="zz-card"
        :class="{ 'is-multi': multi, 'is-checked': multi && isChecked(c.key) }"
        role="button"
        tabindex="0"
        @click="onCard(c.row)"
        @keydown.enter.prevent="onCard(c.row)"
        @pointerdown="onPressStart($event, c.row)"
        @pointermove="onPressMove"
        @pointerup="cancelPress"
        @pointercancel="cancelPress"
        @pointerleave="cancelPress"
        @contextmenu.prevent
      >
        <span v-if="multi" class="zz-card-check" role="checkbox" :aria-checked="isChecked(c.key)"><i /></span>
        <div class="zz-card-body">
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
          <div v-if="$slots['col-ops'] && !multi" class="zz-card-ops" @click.stop>
            <slot name="col-ops" v-bind="{ row: c.row, $index: c.index }" />
          </div>
        </div>
      </div>
    </div>
    <RowActionSheet v-if="ops === 'sheet'" v-model="sheet.open" :title="sheetTitle">
      <slot v-if="sheet.row" name="col-ops" v-bind="{ row: sheet.row, $index: sheet.index }" />
    </RowActionSheet>
  </div>
</template>

<style scoped>
.zz-viewbar { flex-shrink: 0; display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-8); height: 32px; padding: 0 var(--zz-space-8); background: #fff; border-bottom: 1px solid var(--zz-border); }
.zz-viewbar-hint { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); white-space: nowrap; }
.zz-seg { display: inline-flex; margin-left: auto; }
.zz-seg-btn { height: 24px; min-width: 44px; padding: 0 var(--zz-space-8); font: inherit; font-size: var(--zz-fs-12); color: var(--zz-text); background: #fff; border: 1px solid var(--zz-border); cursor: pointer; }
.zz-seg-btn:first-child { border-radius: 2px 0 0 2px; }
.zz-seg-btn:last-child { margin-left: -1px; border-radius: 0 2px 2px 0; }
.zz-seg-btn.is-on { color: #fff; background: var(--zz-primary); border-color: var(--zz-primary); position: relative; z-index: 1; }
.zz-applist.is-click :deep(.el-table__body tbody tr) { cursor: pointer; }
.zz-applist { flex: 1; min-height: 0; min-width: 0; display: flex; flex-direction: column; }
.zz-applist-cards {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-8);
  padding: var(--zz-space-8);
  background: var(--zz-page-bg);
}
.zz-card {
  flex-shrink: 0;
  display: flex;
  align-items: stretch;
  min-height: var(--row-min);
  padding: var(--zz-space-8) var(--zz-space-12);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 4px;
  cursor: pointer;
  touch-action: manipulation;
  user-select: none;
  transition: background var(--zz-tap-feedback-ms) ease;
}
.zz-card-body { flex: 1; min-width: 0; display: flex; flex-direction: column; justify-content: center; gap: var(--zz-space-4); }
.zz-card:active { background: var(--zz-tap-active-bg); }
.zz-card.is-checked { background: var(--zz-info-bg); border-color: var(--zz-primary); }
.zz-card-check { flex-shrink: 0; width: var(--zz-tap-min); margin: calc(-1 * var(--zz-space-8)) var(--zz-space-4) calc(-1 * var(--zz-space-8)) calc(-1 * var(--zz-space-12)); display: flex; align-items: center; justify-content: center; }
.zz-card-check i { width: 22px; height: 22px; border: 2px solid var(--zz-border); border-radius: 2px; background: #fff; box-sizing: border-box; }
.zz-card.is-checked .zz-card-check i { border-color: var(--zz-primary); background: var(--zz-primary) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M3 8.5l3.2 3.2L13 5' fill='none' stroke='%23fff' stroke-width='2'/%3E%3C/svg%3E") center / 100% no-repeat; }
.zz-card-ops { display: flex; flex-wrap: wrap; gap: var(--zz-op-gap); padding-top: var(--zz-space-8); border-top: 1px solid var(--zz-border); cursor: default; }
.zz-card-ops > :deep(.zz-op),
.zz-card-ops > :deep(span) { flex: 1; display: flex; }
.zz-card-ops :deep(span > .zz-op) { flex: 1; }
.zz-card-ops > :deep(.zz-op) { justify-content: center; }
.zz-batch { flex-shrink: 0; display: flex; align-items: center; gap: var(--zz-op-gap); padding: var(--zz-space-8) var(--zz-page-pad-x); background: var(--zz-info-bg); border-bottom: 1px solid var(--zz-border); }
.zz-batch-n { margin-right: auto; font-size: var(--zz-fs-14); font-weight: 600; color: var(--zz-info-text); }
.zz-batch-btn { min-width: var(--zz-op-min); height: var(--zz-op-min); padding: 0 var(--zz-space-16); font: inherit; font-size: var(--zz-fs-14); color: var(--zz-text); background: #fff; border: 1px solid var(--zz-border); border-radius: 2px; cursor: pointer; touch-action: manipulation; }
.zz-batch-btn:active { background: var(--zz-tap-active-bg); }
@media (max-width: 1023.98px) and (max-height: 520px) {
  .zz-viewbar { height: 26px; }
}
@media (max-width: 1023.98px) {
  .zz-batch-btn { min-width: 0; height: var(--zz-btn-h); padding: 0 var(--zz-space-12); }
}
.zz-card:focus-visible { outline: 2px solid var(--zz-primary); outline-offset: -2px; }
.zz-card-head { display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-8); min-height: 24px; }
.zz-card-title { flex: 1; min-width: 0; font-size: var(--zz-fs-14); font-weight: 600; color: var(--zz-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.zz-card-subs { display: flex; flex-wrap: wrap; justify-content: space-between; gap: var(--zz-space-4) var(--zz-space-16); }
.zz-card-sub { display: flex; align-items: baseline; gap: var(--zz-space-8); min-width: 0; font-size: var(--zz-fs-14); }
.zz-card-label { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); white-space: nowrap; }
.zz-card-value { color: var(--zz-text); font-variant-numeric: tabular-nums; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.zz-card-empty { padding: var(--zz-space-24); text-align: center; color: var(--zz-text-secondary); font-size: var(--zz-fs-14); }
</style>
