<script setup>
// 库存业务单据的只读列表（移仓 / 盘点 / 库存调整 / 其他入库 / 其他出库；kind 决定）：日期 / 状态标签 + 仓库多选 + 搜索，
// 窄屏同销售订单收成一行筛选条 + 高级查询抽屉。点行看明细；新建 / 修改走侧栏「+」的旧版内嵌面板。
import { computed, onActivated, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import StatusTag from '@/components/StatusTag.vue';
import { DATE_OPTIONS, buildGroupTags, presetRange, sanitizeSelection } from '@/components/list/filterBar';
import { buildPickerTags } from '@/components/list/pickSheet';
import { fetchReadDocs } from '@/api/docRead';
import { HISTORY_CATS, docInCat, docOpenPath, readKind, summarizeRead } from '@/api/adapters/docRead';
import { DOC_KINDS, LIST_LIMIT, PHASE_TONE } from '@/api/adapters/saleOrder';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import DocReadDialog from './docread/DocReadDialog.vue';

const props = defineProps({ kind: { type: String, default: 'stock_transfer' } });
const K = readKind(props.kind);
const MEMORY_KEY = K.tableKey;
const auth = useAuthStore();
const router = useRouter();
// 有 editKind 的（移仓单）：新增 / 点行进 Vue 开单页，不再用只读弹窗
const E = K.editKind ? DOC_KINDS[K.editKind] : null;
const canAdd = computed(() => !!E && auth.can(E.writePerm));
const wide = useIsWide();

const filters = reactive({ range: [], status: '', q: '' });
const all = ref([]);
const truncated = ref(false);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const bar = ref({ date: '', status: '', cat: '' });
const barGroups = [
  { key: 'date', label: '日期', options: DATE_OPTIONS, custom: true },
  ...(K.statusOptions.length ? [{ key: 'status', label: '状态', options: K.statusOptions }] : []),
  // 经营历程（全部单据类型混排）才有的「类别」筛选，前端过滤
  ...(K.allTypes ? [{ key: 'cat', label: '类别', options: HISTORY_CATS.map((c) => ({ value: c.value, label: c.label })) }] : []),
];
const customRange = ref([]);
const picked = ref({ wh: [] });
{
  const saved = loadFilter(auth.user, MEMORY_KEY) || {};
  const restored = sanitizeSelection(barGroups, { filters: saved.bar, range: saved.range });
  bar.value = restored.filters;
  customRange.value = restored.range;
  picked.value = { wh: Array.isArray(saved.wh) ? saved.wh.filter((v) => typeof v === 'string') : [] };
}
watch([bar, customRange, picked], () => saveFilter(auth.user, MEMORY_KEY, { bar: bar.value, range: customRange.value, wh: picked.value.wh }), { deep: true });

const whOptions = computed(() => {
  const set = new Set([...all.value.flatMap((r) => [r.warehouse, r.warehouseTo]), ...picked.value.wh]);
  return [...set].filter(Boolean).sort().map((v) => ({ value: v, label: v }));
});
const pickers = computed(() => [{ key: 'wh', label: '仓库', title: '选择仓库（可多选）', options: whOptions.value }]);
const tags = computed(() => [...buildGroupTags(barGroups, bar.value, customRange.value), ...buildPickerTags(pickers.value, picked.value)]);

const shown = computed(() => {
  const byCat = K.allTypes && bar.value.cat ? all.value.filter((r) => docInCat(r.docType, bar.value.cat)) : all.value;
  return picked.value.wh.length ? byCat.filter((r) => picked.value.wh.includes(r.warehouse) || picked.value.wh.includes(r.warehouseTo)) : byCat;
});
const list = useClientPage(shown, wide);
const { rows, page, pageSize } = list;
const totals = computed(() => summarizeRead(shown.value));
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });
const emptyText = computed(() => (tags.value.length || filters.q ? `当前筛选下没有${K.title}，可点「高级查询」→「重置」` : `暂无${K.title}`));

const columns = [
  { prop: 'docNo', label: '单据编号', width: 190, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  ...(K.allTypes ? [{ prop: 'typeLabel', label: '单据类型', width: 120, sortable: 'custom', card: 'sub' }] : []),
  { prop: 'docDate', label: '业务日期', width: 116, sortable: 'custom' },
  { prop: 'statusLabel', label: '状态', width: 100, align: 'center', sortable: 'custom', noTooltip: true },
  { prop: 'warehouse', label: K.whLabel, width: 130, sortable: 'custom', card: 'sub' },
  ...(K.hasTo ? [{ prop: 'warehouseTo', label: '调入仓库', width: 130, sortable: 'custom' }] : []),
  { prop: 'totalQty', label: K.qtyLabel, width: 120, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => qty(r.totalQty) },
  { prop: 'totalAmt', label: K.amtLabel, width: 130, align: 'right', sortable: 'custom' },
  { prop: 'createdBy', label: '经手人', width: 110, sortable: 'custom' },
  { prop: 'remark', label: '单据备注', minWidth: 180 },
  { prop: 'ops', label: '操作', width: 90, locked: 'right', className: 'col-ops', noTooltip: true },
];

function syncFilters() {
  filters.status = bar.value.status || '';
  filters.range = bar.value.date === 'custom' ? customRange.value : presetRange(bar.value.date);
}

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchReadDocs(props.kind, { ...filters, limit: LIST_LIMIT });
    if (my !== seq) return;
    all.value = r.rows;
    truncated.value = r.truncated;
    list.clamp();
  } catch (e) {
    if (my !== seq) return;
    all.value = [];
    truncated.value = false;
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}

function onSearch() {
  syncFilters();
  list.reset();
  load();
}
function clearTag(key) {
  if (key === 'wh') picked.value = { wh: [] };
  else {
    bar.value = { ...bar.value, [key]: '' };
    if (key === 'date') customRange.value = [];
  }
  onSearch();
}
function clearTags() {
  bar.value = { date: '', status: '', cat: '' };
  customRange.value = [];
  picked.value = { wh: [] };
  onSearch();
}
const onScan = (code) => {
  filters.q = code;
  onSearch();
};

const detailRef = ref(null);
const openRow = (row) => {
  if (E) return router.push(`${E.listPath}/${row.id}`);
  if (K.allTypes) {
    const to = docOpenPath(row.docType, row.id);
    if (to) return router.push(to);
  }
  return detailRef.value.open(row.id);
};
const openNew = () => router.push(E.newPath);
const statusTone = (row) => PHASE_TONE[row.phase];

const CSV_HEAD = ['单据编号', ...(K.allTypes ? ['单据类型'] : []), '业务日期', '状态', K.whLabel, ...(K.hasTo ? ['调入仓库'] : []), K.qtyLabel, K.amtLabel, '经手人', '单据备注'];
const csvRow = (r) => [r.docNo, ...(K.allTypes ? [r.typeLabel] : []), r.docDate, r.statusLabel, r.warehouse, ...(K.hasTo ? [r.warehouseTo] : []), r.totalQty, r.totalAmt, r.createdBy, r.remark];
function onExportPicked(sel) {
  downloadCsv(`${K.title}_所选${sel.length}张_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, sel.map(csvRow));
  notifySuccess(`已导出所选 ${sel.length} 张`);
}
function onExport() {
  if (!shown.value.length) return notifyError(new Error(`当前没有可导出的${K.title}`));
  downloadCsv(`${K.title}_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, list.sorted.value.map(csvRow));
  notifySuccess(`已导出 ${shown.value.length} 张`);
}

onActivated(() => {
  syncFilters();
  load();
});
useHotkeys({ F1: () => (canAdd.value ? openNew() : false), F5: () => load() });
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="filters.q"
      v-model:filters="bar"
      v-model:range="customRange"
      v-model:picked="picked"
      :pickers="pickers"
      :placeholder="`搜索 单号 / 仓库 / 备注 / 商品`"
      :groups="barGroups"
      :show-add="!!E"
      :add-text="E ? E.addText : '新增'"
      :add-disabled="!canAdd"
      :add-tip="canAdd ? '' : (E ? E.deny : '')"
      @add="openNew"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
      @export="onExport"
      @scan="onScan"
    />

    <div class="so-table">
      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <AppList
        :table-key="K.tableKey"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="id"
        status-field="statusLabel"
        :status-tone="statusTone"
        selection
        :empty-text="emptyText"
        @row-click="openRow"
        @sort-change="list.onSort"
      >
        <template #col-docNo="{ row }">
          <el-link type="primary" underline="never" @click.stop="openRow(row)">{{ row.docNo }}</el-link>
        </template>
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-statusLabel="{ row }"><StatusTag :label="row.statusLabel" :tone="PHASE_TONE[row.phase]" /></template>
        <template #col-totalQty="{ row }">{{ qty(row.totalQty) }}</template>
        <template #col-totalAmt="{ row }">{{ fmtMoney(row.totalAmt) }}</template>
        <template #batch="{ rows: sel }">
          <el-button class="zz-op" plain type="primary" @click="onExportPicked(sel)">导出所选</el-button>
        </template>
        <template #col-ops="{ row }">
          <el-button class="zz-op" plain type="primary" @click.stop="openRow(row)">{{ E && row.phase === 'draft' && canAdd ? '编辑' : '详情' }}</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">
        合计（当前筛选 {{ totals.count }} 张）<template v-if="!K.allTypes">　{{ K.qtyLabel }} {{ qty(totals.totalQty) }}　{{ K.amtLabel }} {{ fmtMoney(totals.totalAmt) }}</template>
        <template v-if="truncated">　<em class="warn">仅显示最近 {{ LIST_LIMIT }} 张，请缩小日期范围</em></template>
      </span>
      <LoadMore v-if="!wide" :shown="rows.length" :total="totals.count" :loading="loading" @more="list.onMore" />
      <el-pagination
        v-else
        background
        :pager-count="7"
        layout="total, sizes, prev, pager, next, jumper"
        :page-sizes="[20, 50, 100]"
        :page-size="pageSize"
        :total="totals.count"
        :current-page="page"
        @current-change="(p) => (page = p)"
        @size-change="list.onSize"
      />
    </div>

    <DocReadDialog ref="detailRef" :kind="props.kind" />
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
</style>
