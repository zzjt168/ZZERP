<script setup>
// 调价单 / 成本调整单列表（kind 决定）：日期 / 状态 + 搜索，窄屏一行筛选条 + 高级查询抽屉；点行进弹窗看 / 改草稿 / 确认 / 撤销。
import { computed, nextTick, onActivated, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import StatusTag from '@/components/StatusTag.vue';
import { DATE_OPTIONS, buildGroupTags, presetRange, sanitizeSelection } from '@/components/list/filterBar';
import { fetchAdjusts } from '@/api/adjust';
import { ADJUST_STATUS_OPTIONS, adjustKind, filterAdjusts, summarizeAdjusts } from '@/api/adapters/adjust';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import AdjustDialog from './adjust/AdjustDialog.vue';

const props = defineProps({ kind: { type: String, default: 'price' } });
const K = adjustKind(props.kind);
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const wide = useIsWide();
const canAdd = computed(() => K.writePerms.some((p) => auth.can(p)));

const filters = reactive({ q: '' });
const all = ref([]);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const bar = ref({ date: '', status: '' });
const barGroups = [
  { key: 'date', label: '日期', options: DATE_OPTIONS, custom: true },
  { key: 'status', label: '状态', options: ADJUST_STATUS_OPTIONS },
];
const customRange = ref([]);
{
  const saved = loadFilter(auth.user, K.tableKey) || {};
  const restored = sanitizeSelection(barGroups, { filters: saved.bar, range: saved.range });
  bar.value = restored.filters;
  customRange.value = restored.range;
}
watch([bar, customRange], () => saveFilter(auth.user, K.tableKey, { bar: bar.value, range: customRange.value }), { deep: true });
const tags = computed(() => buildGroupTags(barGroups, bar.value, customRange.value));

const shown = computed(() => filterAdjusts(all.value, { range: bar.value.date === 'custom' ? customRange.value : presetRange(bar.value.date), status: bar.value.status }));
const list = useClientPage(shown, wide);
const { rows, page, pageSize } = list;
const totals = computed(() => summarizeAdjusts(shown.value));
const emptyText = computed(() => (tags.value.length || filters.q ? `当前筛选下没有${K.title}，可点「高级查询」→「重置」` : `暂无${K.title}`));

const columns = [
  { prop: 'docNo', label: '单据编号', width: 190, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'docDate', label: '业务日期', width: 116, sortable: 'custom' },
  { prop: 'statusLabel', label: '状态', width: 100, align: 'center', sortable: 'custom', noTooltip: true },
  { prop: 'lineCount', label: '明细行数', width: 100, align: 'right', sortable: 'custom', card: 'sub' },
  ...(props.kind === 'cost' ? [{ prop: 'deltaAmt', label: '调整金额', width: 130, align: 'right', sortable: 'custom', card: 'sub' }] : []),
  { prop: 'createdBy', label: '制单人', width: 110, sortable: 'custom' },
  { prop: 'confirmedBy', label: '确认人', width: 110 },
  { prop: 'remark', label: '备注', minWidth: 180 },
  { prop: 'ops', label: '操作', width: 90, locked: 'right', className: 'col-ops', noTooltip: true },
];

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchAdjusts(props.kind, { status: bar.value.status, q: filters.q.trim() });
    if (my !== seq) return;
    all.value = r;
    list.clamp();
  } catch (e) {
    if (my !== seq) return;
    all.value = [];
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}

function onSearch() {
  list.reset();
  load();
}
function clearTag(key) {
  bar.value = { ...bar.value, [key]: '' };
  if (key === 'date') customRange.value = [];
  onSearch();
}
function clearTags() {
  bar.value = { date: '', status: '' };
  customRange.value = [];
  onSearch();
}

const dlg = ref(null);
const openRow = (row) => dlg.value.open(row);
const openNew = () => dlg.value.open(null);

const CSV_HEAD = ['单据编号', '业务日期', '状态', '明细行数', ...(props.kind === 'cost' ? ['调整金额'] : []), '制单人', '确认人', '备注'];
const csvRow = (r) => [r.docNo, r.docDate, r.statusLabel, r.lineCount, ...(props.kind === 'cost' ? [r.deltaAmt] : []), r.createdBy, r.confirmedBy, r.remark];
function onExport() {
  if (!shown.value.length) return notifyError(new Error(`当前没有可导出的${K.title}`));
  downloadCsv(`${K.title}_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, list.sorted.value.map(csvRow));
  notifySuccess(`已导出 ${shown.value.length} 张`);
}

function consumeQuickAdd() {
  if (route.path !== K.listPath || route.query.add !== '1') return;
  router.replace({ path: K.listPath });
  nextTick(() => canAdd.value && openNew());
}
watch(() => route.query.add, consumeQuickAdd);

onActivated(() => {
  load();
  consumeQuickAdd();
});
useHotkeys({ F1: () => (canAdd.value ? openNew() : false), F5: () => load() });
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="filters.q"
      v-model:filters="bar"
      v-model:range="customRange"
      placeholder="搜索 单号 / 商品 / 备注"
      :groups="barGroups"
      :add-text="K.addText"
      :add-disabled="!canAdd"
      :add-tip="canAdd ? '' : K.deny"
      :show-scan="false"
      :tags="tags"
      @add="openNew"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
      @export="onExport"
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
        :status-tone="(r) => r.tone"
        :empty-text="emptyText"
        @row-click="openRow"
        @sort-change="list.onSort"
      >
        <template #col-docNo="{ row }">
          <el-link type="primary" underline="never" @click.stop="openRow(row)">{{ row.docNo }}</el-link>
        </template>
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-statusLabel="{ row }"><StatusTag :label="row.statusLabel" :tone="row.tone" /></template>
        <template #col-deltaAmt="{ row }">{{ fmtMoney(row.deltaAmt) }}</template>
        <template #col-ops="{ row }">
          <el-button class="zz-op" plain type="primary" @click.stop="openRow(row)">{{ row.status === 'draft' && canAdd ? '编辑' : '详情' }}</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">合计（当前筛选 {{ totals.count }} 张，明细 {{ totals.lines }} 行）</span>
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

    <AdjustDialog ref="dlg" :kind="props.kind" @changed="load" />
  </div>
</template>

<style scoped>
.so { display: flex; flex-direction: column; height: 100%; min-height: 0; margin: calc(-1 * var(--zz-page-pad-x)); background: #fff; }
.so-table { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.so-table > .bt { flex: 1; }
.so-pager { flex-shrink: 0; position: sticky; bottom: 0; display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-12); padding: var(--zz-space-8) var(--zz-page-pad-x); border-top: 1px solid var(--zz-border); background: #fff; }
.so-total { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.so-total .warn { color: var(--zz-warn-text); font-style: normal; }
</style>
