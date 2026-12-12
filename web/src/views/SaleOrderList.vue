<script>
export default { name: 'SalesOrders' };
</script>

<script setup>
import { computed, onActivated, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { DATE_OPTIONS, buildGroupTags, presetRange, sanitizeSelection } from '@/components/list/filterBar';
import { sliceUpTo } from '@/components/list/loadMore';
import { buildPickerTags } from '@/components/list/pickSheet';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { useIsWide } from '@/composables/useIsWide';
import StatusTag from '@/components/StatusTag.vue';
import { useHotkeys } from '@/composables/useHotkeys';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { confirmOrder, deleteOrder, fetchOrders, fetchWarehouses, recallOrder } from '@/api/saleOrders';
import { LIST_LIMIT, PHASE_TONE, STATUS_OPTIONS, WRITE_PERM, paginate, sortRows, summarize } from '@/api/adapters/saleOrder';
import { useAuthStore } from '@/stores/auth';
import { fmtMoney } from '@/utils';

const router = useRouter();
const auth = useAuthStore();
const canWrite = computed(() => auth.can(WRITE_PERM));
const wide = useIsWide();

const filters = reactive({ range: [], partner: '', status: '', q: '' });
const sort = reactive({ prop: '', order: '' });
const page = ref(1);
const pageSize = ref(50);
const all = ref([]);
const truncated = ref(false);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

// 仓库多选（弹窗「已选 N 个」）：后端订单列表没有仓库参数，前端按已载入的订单过滤
const picked = ref({ wh: [] });
const whNames = ref([]);
const whOptions = computed(() => {
  const set = new Set([...whNames.value, ...all.value.map((r) => r.warehouse).filter(Boolean), ...picked.value.wh]);
  return [...set].map((v) => ({ value: v, label: v }));
});
fetchWarehouses()
  .then((list) => (whNames.value = list.map((w) => w.name).filter(Boolean)))
  .catch(() => {});
const pickers = computed(() => [{ key: 'wh', label: '仓库', title: '选择出库仓库（可多选）', options: whOptions.value }]);
const shown = computed(() => (picked.value.wh.length ? all.value.filter((r) => picked.value.wh.includes(r.warehouse)) : all.value));

const sorted = computed(() => sortRows(shown.value, sort.prop, sort.order));
// 窄屏：「加载更多」每次多露 NARROW_STEP 张（page 是已露出的段数）；宽屏：按页码翻页
const NARROW_STEP = 20;
const step = computed(() => (wide.value ? pageSize.value : NARROW_STEP));
const rows = computed(() => (wide.value ? paginate(sorted.value, page.value, pageSize.value) : sliceUpTo(sorted.value, page.value, NARROW_STEP)));
const totals = computed(() => summarize(shown.value));
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });

// 列与旧壳 soDocsColumns 一致：选择 / 单据编号（左锁，最多两列）… 操作（右 sticky，th/td 同宽 240）
const columns = [
  { prop: 'docNo', label: '单据编号', width: 190, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'docDate', label: '业务日期', width: 116, sortable: 'custom' },
  { prop: 'remark', label: '单据备注', minWidth: 160, sortable: 'custom' },
  { prop: 'statusLabel', label: '状态', width: 100, align: 'center', sortable: 'custom', noTooltip: true },
  { prop: 'partner', label: '客户名称', minWidth: 220, sortable: 'custom', card: 'sub' },
  { prop: 'totalAmt', label: '订货金额', width: 130, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => fmtMoney(r.totalAmt) },
  { prop: 'warehouse', label: '出库仓库', width: 120, sortable: 'custom' },
  { prop: 'salesperson', label: '业务员', width: 110, sortable: 'custom' },
  { prop: 'totalQty', label: '订货数量', width: 110, align: 'right', sortable: 'custom' },
  { prop: 'paidAmt', label: '收款金额', width: 130, align: 'right', sortable: 'custom' },
  { prop: 'ops', label: '操作', width: 240, locked: 'right', className: 'col-ops', noTooltip: true },
];

// 筛选条：日期 / 状态用标签点选；日期「自定义」时起止由日期选择器给出
const bar = ref({ date: '', status: '' });
const barGroups = [
  { key: 'date', label: '日期', options: DATE_OPTIONS, custom: true },
  { key: 'status', label: '状态', options: STATUS_OPTIONS.filter((o) => o.value) },
];
const customRange = ref([]);

// 筛选记忆（按账号）：日期 / 状态 / 自定义区间；进页自动套用，顶部标签回显，点标签清除该项
const MEMORY_KEY = 'sale-orders';
{
  const saved = loadFilter(auth.user, MEMORY_KEY) || {};
  const restored = sanitizeSelection(barGroups, { filters: saved.bar, range: saved.range });
  bar.value = restored.filters;
  customRange.value = restored.range;
  // 仓库选项取自已载入订单，此时还没数据，先按记忆原样放行，载入后若选项不存在也只是过滤出 0 条并回显标签，可一键清除
  picked.value = { wh: Array.isArray(saved.wh) ? saved.wh.filter((v) => typeof v === 'string') : [] };
}
watch([bar, customRange, picked], () => saveFilter(auth.user, MEMORY_KEY, { bar: bar.value, range: customRange.value, wh: picked.value.wh }), { deep: true });
const tags = computed(() => [...buildGroupTags(barGroups, bar.value, customRange.value), ...buildPickerTags(pickers.value, picked.value)]);
function clearTag(key) {
  if (key === 'wh') picked.value = { wh: [] };
  else {
    bar.value = { ...bar.value, [key]: '' };
    if (key === 'date') customRange.value = [];
  }
  onSearch();
}
function clearTags() {
  bar.value = { date: '', status: '' };
  customRange.value = [];
  picked.value = { wh: [] };
  onSearch();
}

function syncFilters() {
  filters.status = bar.value.status || '';
  filters.range = bar.value.date === 'custom' ? customRange.value : presetRange(bar.value.date);
}

function onScan(code) {
  filters.q = code;
  onSearch();
}

const CSV_HEAD = ['单据编号', '业务日期', '状态', '客户名称', '订货金额', '订货数量', '收款金额', '出库仓库', '业务员', '单据备注'];
const csvRow = (r) => [r.docNo, r.docDate, r.statusLabel, r.partner, r.totalAmt, r.totalQty, r.paidAmt, r.warehouse, r.salesperson, r.remark];

function onExportPicked(picked) {
  downloadCsv(`销售订单_所选${picked.length}张_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, picked.map(csvRow));
  notifySuccess(`已导出所选 ${picked.length} 张`);
}

function onExport() {
  if (!shown.value.length) return notifyError(new Error('当前没有可导出的订单'));
  downloadCsv(
    `销售订单_${new Date().toISOString().slice(0, 10)}.csv`,
    CSV_HEAD,
    sorted.value.map(csvRow),
  );
  notifySuccess(`已导出 ${shown.value.length} 张`);
}

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchOrders({ ...filters, limit: LIST_LIMIT });
    if (my !== seq) return;
    all.value = r.rows;
    truncated.value = r.truncated;
    const pages = Math.max(1, Math.ceil(shown.value.length / step.value));
    if (page.value > pages) page.value = pages;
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
  page.value = 1;
  load();
}
function onSort({ prop, order }) {
  sort.prop = prop || '';
  sort.order = order === 'ascending' ? 'asc' : order === 'descending' ? 'desc' : '';
  page.value = 1;
}
function onMore() {
  page.value += 1;
}
function onSize(n) {
  pageSize.value = n;
  page.value = 1;
}

const openOrder = (id) => router.push(`/sales/orders/${id}`);
const openNew = () => router.push('/sales/orders/new');
const statusTone = (row) => PHASE_TONE[row.phase];
const onRowClick = (row) => openOrder(row.id);

async function onConfirm(row) {
  if (!(await confirmAction({ title: '审核订单', message: `确认审核订单「${row.docNo}」？审核后不能直接修改，需先弃审。`, confirmText: '审核' }))) return;
  try {
    await confirmOrder(row.id, (tip) => confirmAction({ title: '审核确认', message: tip, confirmText: '继续审核' }));
    notifySuccess('已审核');
  } catch (e) {
    notifyError(e);
  }
  load();
}

async function onRecall(row) {
  if (!(await confirmAction({ title: '弃审订单', message: `确认弃审订单「${row.docNo}」？订单将回到草稿，已转出销售单的订单不能弃审。`, confirmText: '弃审', danger: true }))) return;
  try {
    await recallOrder(row.id);
    notifySuccess('已弃审，订单回到草稿');
  } catch (e) {
    notifyError(e);
  }
  load();
}

async function onDelete(row) {
  if (!(await confirmAction({ title: '删除订单', message: `确定删除订单「${row.docNo}」？删除后不可恢复，已转出销售单的订单系统会拒绝。`, danger: true }))) return;
  try {
    await deleteOrder(row.id);
    notifySuccess('已删除');
  } catch (e) {
    notifyError(e);
  }
  load();
}

// 标签页 keep-alive：每次回到列表都刷新（别的标签里可能刚保存/审核过）
onActivated(() => {
  syncFilters();
  load();
});

// F1 新增 / F5 只刷新本标签数据（不整页刷新）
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
      v-model:picked="picked"
      :pickers="pickers"
      placeholder="搜索 单号 / 客户 / 备注 / 商品"
      :groups="barGroups"
      add-text="新增订单"
      :add-disabled="!canWrite"
      :add-tip="canWrite ? '' : '您的岗位无销售开单权限'"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
      @add="openNew"
      @export="onExport"
      @scan="onScan"
    />

    <div class="so-table">
      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <AppList
        table-key="sale-orders"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="id"
        status-field="statusLabel"
        :status-tone="statusTone"
        selection
        empty-text="暂无销售订单"
        @row-click="onRowClick"
        @sort-change="onSort"
      >
        <template #col-docNo="{ row }">
          <el-link type="primary" underline="never" @click.stop="openOrder(row.id)">{{ row.docNo }}</el-link>
        </template>
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-statusLabel="{ row }"><StatusTag :label="row.statusLabel" :tone="PHASE_TONE[row.phase]" /></template>
        <template #col-totalAmt="{ row }">{{ fmtMoney(row.totalAmt) }}</template>
        <template #col-totalQty="{ row }">{{ qty(row.totalQty) }}</template>
        <template #col-paidAmt="{ row }">{{ fmtMoney(row.paidAmt) }}</template>
        <template #batch="{ rows: picked }">
          <el-button class="zz-op" plain type="primary" @click="onExportPicked(picked)">导出所选</el-button>
        </template>
        <template #col-ops="{ row }">
          <template v-if="row.phase === 'draft'">
            <el-button class="zz-op" plain type="primary" @click.stop="openOrder(row.id)">编辑</el-button>
            <el-button class="zz-op" plain type="primary" :disabled="!canWrite" @click.stop="onConfirm(row)">审核</el-button>
            <el-button class="zz-op" plain type="danger" :disabled="!canWrite" @click.stop="onDelete(row)">删除</el-button>
          </template>
          <template v-else>
            <el-button class="zz-op" plain type="primary" @click.stop="openOrder(row.id)">详情</el-button>
            <el-button v-if="row.phase === 'posted'" class="zz-op" plain type="primary" :disabled="!canWrite" @click.stop="onRecall(row)">弃审</el-button>
            <el-button v-if="row.phase === 'posted'" class="zz-op" plain type="danger" :disabled="!canWrite" @click.stop="onDelete(row)">删除</el-button>
          </template>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span class="so-total">
        <template v-if="loading && !all.length">合计：加载中…（一次取最近 {{ LIST_LIMIT }} 张，网络慢时请稍候）</template>
        <template v-else>合计（当前筛选 {{ totals.count }} 张）　订货数量 {{ qty(totals.totalQty) }}　订货金额 {{ fmtMoney(totals.totalAmt) }}</template>
        <template v-if="truncated">　<em class="warn">仅显示最近 {{ LIST_LIMIT }} 张，请缩小日期范围</em></template>
      </span>
      <LoadMore v-if="!wide" :shown="rows.length" :total="totals.count" :loading="loading" @more="onMore" />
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
        @size-change="onSize"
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
/* 窄屏分页条压成一行：合计文字省略，「加载更多」按内容宽度；不再占掉 75px 把表格挤没 */
@media (max-width: 1023.98px) {
  .so-pager { gap: var(--zz-space-8); padding: var(--zz-space-4) var(--zz-space-8); }
  .so-total { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: var(--zz-fs-12); }
  .so-pager :deep(.zz-loadmore) { width: auto; flex: none; }
  .so-pager :deep(.zz-loadmore-btn.el-button) { width: auto; }
}
</style>
