<script setup>
// 通用密度表格（DESIGN.md：行 48 / 表头 44、固定表头、金额右对齐、ellipsis+title）。
// 在 el-table 上加：列宽可拖拽、列排序透传、列显隐/顺序配置（localStorage）、首次加载骨架屏。
// 列定义见 utils/tableConfig.js；单元格用具名插槽 `col-<prop>` 自定义，否则显示 row[prop]（或 formatter）。
import { computed, reactive, ref } from 'vue';
import BaseTableConfig from '@/components/BaseTableConfig.vue';
import {
  clearTableConfig,
  configurableList,
  loadTableConfig,
  moveColumn,
  resolveColumns,
  saveTableConfig,
  setColumnWidth,
  toggleColumn,
} from '@/utils/tableConfig';

defineOptions({ inheritAttrs: false });

const props = defineProps({
  /** localStorage 键：同一张表固定写死（如 'sale-orders'、'products'） */
  tableKey: { type: String, required: true },
  columns: { type: Array, required: true },
  data: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  selection: { type: Boolean, default: false },
  rowKey: { type: String, default: 'id' },
  emptyText: { type: String, default: '暂无数据' },
  skeletonRows: { type: Number, default: 10 },
  /** 窄屏触控表：左冻结「齿轮序号 + 勾选」，编号列随中间列横向滚动；操作列右 sticky */
  frozen: { type: Boolean, default: false },
  /** 冻结序号列的起始偏移（分页时 = (page-1)*pageSize） */
  indexOffset: { type: Number, default: 0 },
});

const cfg = reactive(loadTableConfig(props.tableKey));
const replaceCfg = (next) => {
  cfg.order = next.order;
  cfg.hidden = next.hidden;
  cfg.widths = next.widths;
  saveTableConfig(props.tableKey, { order: cfg.order, hidden: cfg.hidden, widths: cfg.widths });
};

// frozen 时序号由冻结组自己出，带 index 标记的列（如销售订单的「序号」）不再重复渲染
const defs = computed(() => (props.frozen ? props.columns.filter((c) => !c.index) : props.columns));
const cols = computed(() => resolveColumns(defs.value, cfg));
const list = computed(() => configurableList(defs.value, cfg));
const lastProp = computed(() => (cols.value.length ? cols.value[cols.value.length - 1].prop : ''));
// frozen 时左侧只钉「齿轮序号 + 勾选」两列；操作列（locked: 'right'）仍右 sticky，手指不用横滑到底才摸得到
const fixedOf = (c) => (c.locked === 'right' ? 'right' : props.frozen ? undefined : c.locked === 'left' ? 'left' : undefined);

// el-table-column 不支持就地重排：中间列的 key 带上位置，顺序/显隐变化时这些列重建；
// 锁定列（含放配置按钮的最后一列）key 不变，避免配置面板正打开时被销毁
const colKey = (c, i) => (c.locked ? c.prop : `${c.prop}@${i}`);

const tbl = ref(null);
const onDragEnd = (w, _old, column) => replaceCfg(setColumnWidth(cfg, column.property, w));
const onMove = (prop, d) => replaceCfg(moveColumn(defs.value, cfg, prop, d));
const onToggle = (prop, v) => replaceCfg(toggleColumn(defs.value, cfg, prop, v));
const onReset = () => {
  clearTableConfig(props.tableKey);
  replaceCfg({ order: [], hidden: [], widths: {} });
};

const cell = (c, row) => {
  const v = row ? row[c.prop] : '';
  if (c.formatter) return c.formatter(row, v);
  return v == null ? '' : v;
};
const skelWidths = [9, 13, 8, 16, 10, 12, 8];

defineExpose({
  clearSelection: () => tbl.value && tbl.value.clearSelection(),
  toggleRowSelection: (row, selected) => tbl.value && tbl.value.toggleRowSelection(row, selected),
  doLayout: () => tbl.value && tbl.value.doLayout(),
});
</script>

<template>
  <div class="bt zz-table" :class="{ 'is-frozen': frozen }">
    <el-table
      ref="tbl"
      v-bind="$attrs"
      v-loading="loading && data.length > 0"
      :data="data"
      border
      height="100%"
      :row-key="rowKey"
      :row-style="{ height: 'var(--row-h)' }"
      :header-row-style="{ height: 'var(--head-h)' }"
      @header-dragend="onDragEnd"
    >
      <el-table-column v-if="frozen" width="40" fixed="left" align="center" header-align="center" :resizable="false" class-name="zz-idx-col">
        <template #header>
          <BaseTableConfig :list="list" placement="bottom-start" @toggle="onToggle" @move="onMove" @reset="onReset" />
        </template>
        <template #default="{ $index }">{{ indexOffset + $index + 1 }}</template>
      </el-table-column>
      <el-table-column v-if="selection" type="selection" :width="frozen ? 40 : 44" fixed="left" :resizable="false" class-name="zz-sel-col" />
      <el-table-column
        v-for="(c, i) in cols"
        :key="colKey(c, i)"
        :prop="c.prop"
        :label="c.label"
        :width="c.width"
        :min-width="c.minWidth"
        :align="c.align"
        :header-align="c.align"
        :fixed="fixedOf(c)"
        :sortable="c.sortable || false"
        :show-overflow-tooltip="c.tooltip !== false && !c.noTooltip"
        :resizable="c.resizable !== false"
        :class-name="c.className"
      >
        <template #header>
          <span class="bt-h">{{ c.label }}</span>
          <span v-if="!frozen && c.prop === lastProp" class="bt-gear-gap">
            <BaseTableConfig :list="list" @toggle="onToggle" @move="onMove" @reset="onReset" />
          </span>
        </template>
        <template #default="scope">
          <slot :name="`col-${c.prop}`" v-bind="scope">{{ cell(c, scope.row) }}</slot>
        </template>
      </el-table-column>

      <template #empty>
        <div v-if="loading" class="bt-skel" aria-busy="true">
          <div v-for="r in skeletonRows" :key="r" class="bt-skel-row">
            <i v-for="(w, k) in skelWidths" :key="k" :style="{ width: w + '%' }" />
          </div>
        </div>
        <slot v-else name="empty">{{ emptyText }}</slot>
      </template>
    </el-table>
  </div>
</template>

<style scoped>
.bt { height: 100%; min-height: 0; }
.bt-h { vertical-align: middle; }
.bt-gear-gap { margin-left: var(--zz-space-8); vertical-align: middle; }

.bt-skel { padding: 0; width: 100%; }
.bt :deep(.el-table__empty-block) { align-items: flex-start; }
.bt :deep(.el-table__empty-text) { width: 100%; line-height: normal; }
.bt-skel-row { display: flex; align-items: center; gap: var(--zz-space-24); height: var(--row-h); padding: 0 var(--zz-space-16); border-bottom: 1px solid var(--zz-border); }
.bt-skel-row i { display: block; flex: none; height: 14px; border-radius: 2px; background: linear-gradient(90deg, var(--zz-muted-bg) 25%, var(--zz-head-bg) 37%, var(--zz-muted-bg) 63%); background-size: 400% 100%; animation: bt-shimmer 1.4s ease infinite; }
@keyframes bt-shimmer { 0% { background-position: 100% 50%; } 100% { background-position: 0 50%; } }
</style>
