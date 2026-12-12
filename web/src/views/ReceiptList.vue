<script setup>
// 收款单 / 付款单列表（简化版，kind 决定）：日期 / 状态标签 + 搜索，窄屏同销售订单收成一行筛选条 + 高级查询抽屉。
// 数据 /api/erp/docs?type=receipt；新增 / 编辑走弹窗（客户 + 金额 + 备注），草稿可审核 / 删除；已过账的更正走「红冲」（后端收款类单据不支持弃审）。
import { computed, nextTick, onActivated, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import StatusTag from '@/components/StatusTag.vue';
import { DATE_OPTIONS, buildGroupTags, presetRange, sanitizeSelection } from '@/components/list/filterBar';
import { confirmOrder, deleteOrder, fetchOrders } from '@/api/saleOrders';
import { redStornoReceipt, voidReceipt } from '@/api/receipts';
import { LIST_LIMIT, PHASE_TONE, STATUS_OPTIONS, summarize } from '@/api/adapters/saleOrder';
import { canStornoRow, canVoidRow, cashKind } from '@/api/adapters/receipt';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { confirmAction } from '@/utils/confirmAction';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import ReceiptFormDialog from './receipt/ReceiptFormDialog.vue';

const props = defineProps({ kind: { type: String, default: 'receipt' } });
const K = cashKind(props.kind);
const MEMORY_KEY = K.tableKey;
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const wide = useIsWide();
const canWrite = computed(() => auth.can(K.writePerm));

const filters = reactive({ range: [], status: '', q: '' });
const all = ref([]);
const truncated = ref(false);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const list = useClientPage(all, wide);
const { rows, page, pageSize } = list;
const totals = computed(() => summarize(all.value));
const emptyText = computed(() =>
  tags.value.length || filters.q ? `当前筛选下没有${K.title}，可点「高级查询」→「重置」` : `暂无${K.title}，点右上角「新增${K.title}」`,
);

const columns = [
  { prop: 'docNo', label: '单据编号', width: 190, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'docDate', label: '业务日期', width: 116, sortable: 'custom' },
  { prop: 'statusLabel', label: '状态', width: 100, align: 'center', sortable: 'custom', noTooltip: true },
  ...(K.partnerMode === 'none' ? [] : [{ prop: 'partner', label: K.partnerMode === 'select' ? `${K.partnerLabel}名称` : K.partnerLabel, minWidth: 200, sortable: 'custom', card: 'sub' }]),
  ...(K.transfer
    ? [
        { prop: 'warehouse', label: '转出账户', width: 140, sortable: 'custom', card: 'sub' },
        { prop: 'warehouseTo', label: '转入账户', width: 140, sortable: 'custom' },
      ]
    : []),
  { prop: 'totalAmt', label: K.amtLabel, width: 130, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => fmtMoney(r.totalAmt) },
  ...(K.accountLabel ? [{ prop: 'settleAccount', label: K.accountLabel, width: 130, sortable: 'custom' }] : []),
  { prop: 'salesperson', label: '经手人', width: 110, sortable: 'custom' },
  { prop: 'remark', label: '单据备注', minWidth: 180 },
  { prop: 'ops', label: '操作', width: 240, locked: 'right', className: 'col-ops', noTooltip: true },
];

const bar = ref({ date: '', status: '' });
const barGroups = [
  { key: 'date', label: '日期', options: DATE_OPTIONS, custom: true },
  { key: 'status', label: '状态', options: STATUS_OPTIONS.filter((o) => o.value === 'draft' || o.value === 'posted') },
];
const customRange = ref([]);
{
  const saved = loadFilter(auth.user, MEMORY_KEY) || {};
  const restored = sanitizeSelection(barGroups, { filters: saved.bar, range: saved.range });
  bar.value = restored.filters;
  customRange.value = restored.range;
}
watch([bar, customRange], () => saveFilter(auth.user, MEMORY_KEY, { bar: bar.value, range: customRange.value }), { deep: true });
const tags = computed(() => buildGroupTags(barGroups, bar.value, customRange.value));

function syncFilters() {
  filters.status = bar.value.status || '';
  filters.range = bar.value.date === 'custom' ? customRange.value : presetRange(bar.value.date);
}

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchOrders({ ...filters, type: K.type, limit: LIST_LIMIT });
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
  bar.value = { ...bar.value, [key]: '' };
  if (key === 'date') customRange.value = [];
  onSearch();
}
function clearTags() {
  bar.value = { date: '', status: '' };
  customRange.value = [];
  onSearch();
}

const formRef = ref(null);
const openNew = () => {
  if (!canWrite.value) return notifyError(new Error(K.deny));
  formRef.value.open();
};
const openRow = (row) => formRef.value.open(row.id);
const statusTone = (row) => PHASE_TONE[row.phase];

async function onConfirm(row) {
  if (!(await confirmAction({ title: `审核${K.title}`, message: `确认审核${K.title}「${row.docNo}」（${fmtMoney(row.totalAmt)}）？审核后${K.effect}，不能直接修改（更正走「${K.undo === 'void' ? '作废' : '红冲'}」）。`, confirmText: '审核' }))) return;
  try {
    await confirmOrder(row.id, (tip) => confirmAction({ title: '审核确认', message: tip, confirmText: '继续审核' }));
    notifySuccess('已审核');
  } catch (e) {
    notifyError(e);
  }
  load();
}
async function onStorno(row) {
  if (!(await confirmAction({ title: `红冲${K.title}`, message: `确认红冲${K.title}「${row.docNo}」（${fmtMoney(row.totalAmt)}）？将生成一张金额为负的对冲${K.title}，原单保留；这不是退款，只是把这笔${K.title.replace(/单$/, '')}在账上冲掉。`, confirmText: '红冲', danger: true }))) return;
  try {
    await redStornoReceipt(row.id);
    notifySuccess(`已红冲，已生成对冲${K.title}`);
  } catch (e) {
    notifyError(e);
  }
  load();
}
async function onVoid(row) {
  if (!(await confirmAction({ title: `作废${K.title}`, message: `确认作废${K.title}「${row.docNo}」（${fmtMoney(row.totalAmt)}）？作废后这张单不再有效，不能恢复。`, confirmText: '作废', danger: true }))) return;
  try {
    await voidReceipt(row.id);
    notifySuccess('已作废');
  } catch (e) {
    notifyError(e);
  }
  load();
}
async function onDelete(row) {
  if (!(await confirmAction({ title: `删除${K.title}`, message: `确定删除${K.title}「${row.docNo}」？删除后不可恢复。`, danger: true }))) return;
  try {
    await deleteOrder(row.id);
    notifySuccess('已删除');
  } catch (e) {
    notifyError(e);
  }
  load();
}

const CSV_HEAD = ['单据编号', '业务日期', '状态', ...(K.partnerMode === 'none' ? [] : [K.partnerLabel]), ...(K.transfer ? ['转出账户', '转入账户'] : []), K.amtLabel, ...(K.accountLabel ? [K.accountLabel] : []), '经手人', '单据备注'];
const csvRow = (r) => [r.docNo, r.docDate, r.statusLabel, ...(K.partnerMode === 'none' ? [] : [r.partner]), ...(K.transfer ? [r.warehouse, r.warehouseTo] : []), r.totalAmt, ...(K.accountLabel ? [r.settleAccount] : []), r.salesperson, r.remark];
function onExportPicked(picked) {
  downloadCsv(`${K.title}_所选${picked.length}张_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, picked.map(csvRow));
  notifySuccess(`已导出所选 ${picked.length} 张`);
}
function onExport() {
  if (!all.value.length) return notifyError(new Error(`当前没有可导出的${K.title}`));
  downloadCsv(`${K.title}_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, list.sorted.value.map(csvRow));
  notifySuccess(`已导出 ${all.value.length} 张`);
}

// 侧栏「+」/ 首页卡片：带 ?add=1 进来，直接弹新增收款单
function consumeQuickAdd() {
  if (route.path !== K.listPath || route.query.add !== '1') return;
  router.replace({ path: K.listPath });
  nextTick(openNew);
}
watch(() => route.query.add, consumeQuickAdd);

onActivated(() => {
  syncFilters();
  load();
  consumeQuickAdd();
});
useHotkeys({
  F1: () => (canWrite.value ? openNew() : false),
  F5: () => load(),
});
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="filters.q"
      v-model:filters="bar"
      v-model:range="customRange"
      :placeholder="`搜索 单号 / ${K.partnerMode === 'none' ? '账户' : K.partnerLabel} / 备注`"
      :groups="barGroups"
      :add-text="`新增${K.title}`"
      :add-disabled="!canWrite"
      :add-tip="canWrite ? '' : K.deny"
      :show-scan="false"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
      @add="openNew"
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
        <template #col-totalAmt="{ row }">{{ fmtMoney(row.totalAmt) }}</template>
        <template #batch="{ rows: picked }">
          <el-button class="zz-op" plain type="primary" @click="onExportPicked(picked)">导出所选</el-button>
        </template>
        <template #col-ops="{ row }">
          <template v-if="row.phase === 'draft'">
            <el-button class="zz-op" plain type="primary" @click.stop="openRow(row)">编辑</el-button>
            <el-button class="zz-op" plain type="primary" :disabled="!canWrite" @click.stop="onConfirm(row)">审核</el-button>
            <el-button class="zz-op" plain type="danger" :disabled="!canWrite" @click.stop="onDelete(row)">删除</el-button>
          </template>
          <template v-else>
            <el-button class="zz-op" plain type="primary" @click.stop="openRow(row)">详情</el-button>
            <el-button v-if="canStornoRow(K, row)" class="zz-op" plain type="danger" :disabled="!canWrite" @click.stop="onStorno(row)">红冲</el-button>
            <el-button v-if="canVoidRow(K, row)" class="zz-op" plain type="danger" :disabled="!canWrite" @click.stop="onVoid(row)">作废</el-button>
          </template>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">
        合计（当前筛选 {{ totals.count }} 张）　{{ K.amtLabel }} {{ fmtMoney(totals.totalAmt) }}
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

    <ReceiptFormDialog ref="formRef" :kind="K.type" :can-write="canWrite" @saved="load" />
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
