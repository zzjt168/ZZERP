<script setup>
// 报表通用只读页（kind 决定）：期间 / 维度变化才重新请求后端，搜索 / 排序 / 翻页在前端；形态同销售订单（≥1024 表格 + 分页，<1024 表格 + 一行筛选条 + 高级查询抽屉）。
import { computed, onActivated, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { buildGroupTags } from '@/components/list/filterBar';
import { fetchReport, runReportBatch } from '@/api/reports';
import { confirmAction } from '@/utils/confirmAction';
import {
  reportKind,
  PERIOD_OPTIONS,
  DEFAULT_PERIOD,
  periodLabel,
  visibleColumns,
  formatCell,
  applyChips,
  filterReportRows,
  reportTotals,
  isTruncated,
  defaultDim,
} from '@/api/adapters/report';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';

const props = defineProps({
  kind: { type: String, default: 'sales_analysis' },
});

const K = reportKind(props.kind);
const auth = useAuthStore();
const wide = useIsWide();

const router = useRouter();
const keyword = ref('');
const onRow = (row) => K.rowPath && router.push(K.rowPath(row));
const all = ref([]);
const data = ref(null);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

// 构造筛选组
const barGroups = [];
if (K.periodAware) {
  barGroups.push({ key: 'period', label: '期间', options: PERIOD_OPTIONS });
}
if (K.dim) {
  barGroups.push({ key: 'dim', label: K.dim.label, options: K.dim.options });
}
// 前端筛选标签（如订单执行表的「未完成 / 已完成」）：不触发重新请求
for (const chip of K.chips) barGroups.push({ key: chip.key, label: chip.label, options: chip.options });

// 初始 bar 值
const initialBar = {};
if (K.periodAware) {
  initialBar.period = DEFAULT_PERIOD;
}
if (K.dim) {
  initialBar.dim = defaultDim(K.key);
}

// 加载记忆筛选
const saved = loadFilter(auth.user, 'report-' + K.key) || {};
const ok = (g, v) => {
  const group = barGroups.find((x) => x.key === g);
  if (!group) return '';
  return group.options.some((o) => o.value === v) ? v : '';
};
const bar = ref({
  period: K.periodAware ? ok('period', saved.period) || DEFAULT_PERIOD : '',
  dim: K.dim ? ok('dim', saved.dim) || defaultDim(K.key) : '',
  ...Object.fromEntries(K.chips.map((chip) => [chip.key, ok(chip.key, saved[chip.key])])),
});

// 监听 bar 变化保存
watch(bar, () => saveFilter(auth.user, 'report-' + K.key, { ...bar.value }), { deep: true });

// 构造 tags：默认值不显示
const tags = computed(() => {
  const tempBar = { ...bar.value };
  if (K.periodAware && tempBar.period === DEFAULT_PERIOD) tempBar.period = '';
  if (K.dim && tempBar.dim === defaultDim(K.key)) tempBar.dim = '';
  return buildGroupTags(barGroups, tempBar);
});

// 过滤逻辑
const filtered = computed(() => applyChips(filterReportRows(all.value, K.key, bar.value.dim, keyword.value), K.key, bar.value));
const list = useClientPage(filtered, wide);
const { rows, page, pageSize } = list;

// 期间 / 维度变化才重新请求
let loadedKey = '';
const queryKey = () => JSON.stringify([bar.value.period, bar.value.dim]);

// 加载数据
async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const { period, dim } = bar.value;
    loadedKey = queryKey();
    const r = await fetchReport(K.key, { period, dim });
    if (my !== seq) return;
    all.value = r.rows;
    data.value = r.data;
    list.clamp();
  } catch (e) {
    if (my !== seq) return;
    all.value = [];
    data.value = null;
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}


function onSearch() {
  list.reset();
  if (queryKey() !== loadedKey) load();
}
function clearTag(key) {
  bar.value = { ...bar.value, [key]: '' };
  onSearch();
}
function clearTags() {
  bar.value = { period: K.periodAware ? DEFAULT_PERIOD : '', dim: K.dim ? defaultDim(K.key) : '', ...Object.fromEntries(K.chips.map((chip) => [chip.key, ''])) };
  onSearch();
}

// 列定义
const canCost = auth.canViewCost;
const columns = computed(() => [
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  ...visibleColumns(K.key, bar.value.dim, canCost).map((col) => ({
    prop: col.prop,
    label: col.label,
    width: col.width,
    minWidth: col.width ? undefined : 120,
    align: col.align || 'left',
    locked: col.locked,
    card: col.card,
    sortable: 'custom',
    formatter: (r) => (r[col.prop] == null ? '' : formatCell(col.type, r[col.prop])),
  })),
]);

// 表格 key
const tableKey = computed(() => `report-${K.key}-${bar.value.dim || 'x'}`);

// 导出逻辑
const head = () => {
  const cols = visibleColumns(K.key, bar.value.dim, canCost);
  return cols.map((c) => c.label);
};
const csvRow = (r) => {
  const cols = visibleColumns(K.key, bar.value.dim, canCost);
  return cols.map((c) => (r[c.prop] == null ? '' : formatCell(c.type, r[c.prop])));
};
const fileTag = () => {
  const base = `${K.title}`;
  return K.periodAware ? `${base}_${periodLabel(bar.value.period)}` : base;
};
function onExportPicked(sel) {
  downloadCsv(`${fileTag()}_所选${sel.length}条_${new Date().toISOString().slice(0, 10)}.csv`, head(), sel.map(csvRow));
  notifySuccess(`已导出所选 ${sel.length} 条`);
}
const batchCfg = computed(() => (K.batchByDim ? K.batchByDim(bar.value.dim) : K.batch));
const canBatch = computed(() => !!batchCfg.value && auth.can(batchCfg.value.perm));
const batching = ref(false);
async function onBatch(sel) {
  const B = batchCfg.value;
  if (!B || !sel.length || batching.value) return;
  if (!(await confirmAction({ title: B.label, message: B.confirm(sel.length), confirmText: B.label }))) return;
  batching.value = true;
  try {
    const j = await runReportBatch(K.key, sel, bar.value.dim);
    notifySuccess(B.done(j, sel.length));
    await load();
  } catch (e) {
    notifyError(e);
  } finally {
    batching.value = false;
  }
}
function onExport() {
  if (!filtered.value.length) return notifyError(new Error('当前没有可导出的记录'));
  downloadCsv(`${fileTag()}_${new Date().toISOString().slice(0, 10)}.csv`, head(), list.sorted.value.map(csvRow));
  notifySuccess(`已导出 ${filtered.value.length} 条`);
}

// 合计栏：共 N 行 + 接口汇总（或对当前行求和）的各项
const totalText = computed(() => {
  const parts = [`共 ${filtered.value.length} 行`];
  for (const t of reportTotals(K.key, data.value, filtered.value, canCost)) parts.push(`　${t.label} ${t.text}`);
  return parts.join('');
});
const truncated = computed(() => isTruncated(K.key, all.value));

onActivated(load);
useHotkeys({ F5: () => load() });
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="keyword"
      v-model:filters="bar"
      placeholder="搜索 名称 / 单号 / 商品"
      :groups="barGroups"
      :show-add="false"
      :show-scan="false"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
      @export="onExport"
    />

    <p v-if="K.hint" class="rp-hint">{{ K.hint }}</p>

    <div class="so-table">
      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <AppList
        :key="tableKey"
        :table-key="tableKey"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="id"
        selection
        :table-click="!!K.rowPath"
        @row-click="onRow"
        empty-text="没有符合条件的数据"
        @sort-change="list.onSort"
      >
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #batch="{ rows: sel }">
          <el-button class="zz-op" plain type="primary" @click="onExportPicked(sel)">导出所选</el-button>
          <el-button v-if="canBatch" class="zz-op" plain type="danger" :loading="batching" @click="onBatch(sel)">{{ batchCfg.label }}</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">
        {{ totalText }}
        <template v-if="truncated">　<em class="warn">仅显示前 {{ K.limit }} 行，请缩小期间</em></template>
      </span>
      <LoadMore v-if="!wide" :shown="rows.length" :total="filtered.length" :loading="loading" @more="list.onMore" />
      <el-pagination
        v-else
        background
        :pager-count="7"
        layout="total, sizes, prev, pager, next, jumper"
        :page-sizes="[20, 50, 100]"
        :page-size="pageSize"
        :total="filtered.length"
        :current-page="page"
        @current-change="(p) => (page = p)"
        @size-change="list.onSize"
      />
    </div>
  </div>
</template>

<style scoped>
.so { display: flex; flex-direction: column; height: 100%; min-height: 0; margin: calc(-1 * var(--zz-page-pad-x)); background: #fff; }
.so-table { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.so-table > .bt { flex: 1; }
.so-pager { flex-shrink: 0; position: sticky; bottom: 0; display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-12); padding: var(--zz-space-8) var(--zz-page-pad-x); border-top: 1px solid var(--zz-border); background: #fff; }
.so-total { font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.so-total .warn { color: var(--zz-warn-text); font-style: normal; }
.so-table :deep(.el-table__body td.el-table__cell) { font-variant-numeric: tabular-nums; }

.rp-hint { margin: 0; padding: var(--zz-space-4) var(--zz-page-pad-x); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); background: var(--zz-page-bg); }
@media (max-width: 1023.98px) {
  .rp-hint { display: none; }
  /* 合计项多：窄屏单行省略，别把底栏撑成两三行吃掉表格 */
  .so-pager .so-total { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
}
</style>
