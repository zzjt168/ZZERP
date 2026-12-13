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
import { buildPickerTags } from '@/components/list/pickSheet';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { useIsWide } from '@/composables/useIsWide';
import StatusTag from '@/components/StatusTag.vue';
import { useHotkeys } from '@/composables/useHotkeys';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { confirmOrder, deleteOrder, fetchOrdersPage, fetchWarehouses, recallOrder, redStornoOrder } from '@/api/saleOrders';
import ConvertDialog from './ConvertDialog.vue';
import { DOC_KINDS, PHASE_TONE, docKind } from '@/api/adapters/saleOrder';
import { useAuthStore } from '@/stores/auth';
import { fmtMoney } from '@/utils';

// 销售订单 / 进货订单共用本页：kind 决定单据类型、往来方文案、权限与路由
const props = defineProps({ kind: { type: String, default: 'so' } });
const K = docKind(props.kind);

const router = useRouter();
const auth = useAuthStore();
const canWrite = computed(() => auth.can(K.writePerm));
// 订单转单（销售订单→销售单 / 进货订单→进货单）要有目标单据的开单权限
const canConvert = computed(() => !!K.convertTo && auth.can(DOC_KINDS[K.convertTo].writePerm));
const convertRef = ref(null);
const wide = useIsWide();

const filters = reactive({ range: [], partner: '', status: '', q: '' });
const sort = reactive({ prop: '', order: '' });
const page = ref(1);
const pageSize = ref(50);
// 服务端分页：rows = 当前页（宽屏）/ 已加载的前 N 张（窄屏「加载更多」追加）；total / sums = 当前筛选的全部张数与合计
const rows = ref([]);
const total = ref(0);
const sums = ref({ totalQty: 0, totalAmt: 0, paidAmt: 0 });
const loading = ref(false);
const loadError = ref('');
let seq = 0;

// 仓库多选（弹窗「已选 N 个」）：随查询发给后端（warehouses 精确匹配）
const picked = ref({ wh: [] });
const whNames = ref([]);
const whOptions = computed(() => {
  const set = new Set([...whNames.value, ...rows.value.map((r) => r.warehouse).filter(Boolean), ...picked.value.wh]);
  return [...set].map((v) => ({ value: v, label: v }));
});
fetchWarehouses()
  .then((list) => (whNames.value = list.map((w) => w.name).filter(Boolean)))
  .catch(() => {});
const pickers = computed(() => [{ key: 'wh', label: '仓库', title: `选择${K.whLabel}（可多选）`, options: whOptions.value }]);
// 窄屏：「加载更多」每次多取 NARROW_STEP 张追加；宽屏：按页码 / 每页条数向后端取一页
const NARROW_STEP = 20;
const MAX_EXPORT = 5000;
const totals = computed(() => ({ count: total.value, ...sums.value }));
const emptyText = computed(() => (tags.value.length ? `当前筛选（${tags.value.length} 项）下没有订单，可点「高级查询」→「重置」` : `暂无${K.title}`));
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });

// 列与旧壳 soDocsColumns 一致：选择 / 单据编号（左锁，最多两列）… 操作（右 sticky，th/td 同宽 240）
const columns = [
  { prop: 'docNo', label: '单据编号', width: 190, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'docDate', label: '业务日期', width: 116, sortable: 'custom' },
  { prop: 'remark', label: '单据备注', minWidth: 160, sortable: 'custom' },
  { prop: 'statusLabel', label: '状态', width: 100, align: 'center', sortable: 'custom', noTooltip: true },
  { prop: 'partner', label: `${K.partnerLabel}名称`, minWidth: 220, sortable: 'custom', card: 'sub' },
  { prop: 'totalAmt', label: K.amtLabel, width: 130, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => fmtMoney(r.totalAmt) },
  { prop: 'warehouse', label: K.whLabel, width: 120, sortable: 'custom' },
  { prop: 'salesperson', label: K.perLabel, width: 110, sortable: 'custom' },
  { prop: 'totalQty', label: K.qtyLabel, width: 110, align: 'right', sortable: 'custom' },
  { prop: 'paidAmt', label: K.paidLabel, width: 130, align: 'right', sortable: 'custom' },
  { prop: 'ops', label: '操作', width: 240, locked: 'right', className: 'col-ops', noTooltip: true },
];

// 筛选条：日期 / 状态用标签点选；日期「自定义」时起止由日期选择器给出
const bar = ref({ date: '', status: '' });
const barGroups = [
  { key: 'date', label: '日期', options: DATE_OPTIONS, custom: true },
  { key: 'status', label: '状态', options: K.statusOptions },
];
const customRange = ref([]);

// 筛选记忆（按账号）：日期 / 状态 / 自定义区间；进页自动套用，顶部标签回显，点标签清除该项
const MEMORY_KEY = K.tableKey;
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

const CSV_HEAD = ['单据编号', '业务日期', '状态', `${K.partnerLabel}名称`, K.amtLabel, K.qtyLabel, K.paidLabel, K.whLabel, K.perLabel, '单据备注'];
const csvRow = (r) => [r.docNo, r.docDate, r.statusLabel, r.partner, r.totalAmt, r.totalQty, r.paidAmt, r.warehouse, r.salesperson, r.remark];

function onExportPicked(picked) {
  downloadCsv(`${K.title}_所选${picked.length}张_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, picked.map(csvRow));
  notifySuccess(`已导出所选 ${picked.length} 张`);
}

const baseFilters = () => ({ ...filters, type: K.type });
const sortOpts = () => ({ sort: sort.prop, order: sort.order, warehouses: picked.value.wh });

// 导出 = 当前筛选 + 当前排序的全部张数（分批取，最多 MAX_EXPORT 张），不只是当前页
async function onExport() {
  if (!total.value) return notifyError(new Error('当前没有可导出的订单'));
  try {
    const out = [];
    for (let offset = 0; offset < Math.min(total.value, MAX_EXPORT); offset += 500) {
      const r = await fetchOrdersPage(baseFilters(), { ...sortOpts(), offset, limit: 500 });
      out.push(...r.rows);
      if (r.rows.length < 500) break;
    }
    downloadCsv(`${K.title}_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, out.map(csvRow));
    notifySuccess(total.value > MAX_EXPORT ? `已导出前 ${out.length} 张（共 ${total.value} 张，请缩小日期范围）` : `已导出 ${out.length} 张`);
  } catch (e) {
    notifyError(e);
  }
}

/**
 * 取数：宽屏 = 第 page 页；窄屏 = 从头一次取 max(已加载张数, NARROW_STEP)（刷新时保持已展开的长度），more=true 时在末尾追加下一批。
 * 先到先得之外的过期响应（seq 不符）一律丢弃。
 */
async function load({ more = false } = {}) {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    let opts;
    if (wide.value) opts = { offset: (page.value - 1) * pageSize.value, limit: pageSize.value };
    else if (more) opts = { offset: rows.value.length, limit: NARROW_STEP };
    else opts = { offset: 0, limit: Math.min(500, Math.max(rows.value.length, NARROW_STEP)) };
    const r = await fetchOrdersPage(baseFilters(), { ...sortOpts(), ...opts });
    if (my !== seq) return;
    rows.value = !wide.value && more ? [...rows.value, ...r.rows] : r.rows;
    total.value = r.total;
    sums.value = r.sums;
    // 删除 / 筛选后当前页已越界：退回最后一页重取
    if (wide.value && !r.rows.length && r.total > 0 && page.value > 1) {
      page.value = Math.max(1, Math.ceil(r.total / pageSize.value));
      loading.value = false;
      return load();
    }
  } catch (e) {
    if (my !== seq) return;
    rows.value = [];
    total.value = 0;
    sums.value = { totalQty: 0, totalAmt: 0, paidAmt: 0 };
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}

// 同一拍里多处触发（筛选标签 + 仓库选择 + 搜索）合并成一次请求
let reloadQueued = false;
function reload() {
  if (reloadQueued) return;
  reloadQueued = true;
  Promise.resolve().then(() => {
    reloadQueued = false;
    load();
  });
}

function onSearch() {
  syncFilters();
  page.value = 1;
  rows.value = [];
  reload();
}
function onSort({ prop, order }) {
  sort.prop = prop || '';
  sort.order = order === 'ascending' ? 'asc' : order === 'descending' ? 'desc' : '';
  page.value = 1;
  if (!wide.value) rows.value = [];
  reload();
}
const onMore = () => load({ more: true });
function onPage(p) {
  page.value = p;
  load();
}
function onSize(n) {
  pageSize.value = n;
  page.value = 1;
  load();
}
// 仓库多选变了要重取（后端过滤）；首次载入时恢复记忆的选择不触发
watch(picked, () => {
  page.value = 1;
  rows.value = [];
  reload();
});
// 宽窄屏切换（旋转 / 拉窗口）：分页形态不同，重取
watch(wide, () => {
  page.value = 1;
  rows.value = [];
  load();
});

const openOrder = (id) => router.push(`${K.listPath}/${id}`);
const openNew = () => router.push(K.newPath);
const statusTone = (row) => PHASE_TONE[row.phase];
const onRowClick = (row) => openOrder(row.id);

async function onConfirm(row) {
  if (!(await confirmAction({ title: `审核${K.noun}`, message: `确认审核${K.noun}「${row.docNo}」？审核后不能直接修改，${K.recall ? '需先弃审' : '更正走「红冲」'}。`, confirmText: '审核' }))) return;
  try {
    await confirmOrder(row.id, (tip) => confirmAction({ title: '审核确认', message: tip, confirmText: '继续审核' }));
    notifySuccess('已审核');
  } catch (e) {
    notifyError(e);
  }
  load();
}

async function onRecall(row) {
  if (!(await confirmAction({ title: '弃审订单', message: `确认弃审订单「${row.docNo}」？订单将回到草稿，已转出下游单据的订单不能弃审。`, confirmText: '弃审', danger: true }))) return;
  try {
    await recallOrder(row.id);
    notifySuccess('已弃审，订单回到草稿');
  } catch (e) {
    notifyError(e);
  }
  load();
}

async function onStorno(row) {
  if (!(await confirmAction({ title: `红冲${K.title}`, message: `确认红冲${K.title}「${row.docNo}」？将生成一张数量金额取反的红字单并同步冲回库存 / 往来，原单保留并标为「已红冲」；这不是退货，红冲后不能撤销。`, confirmText: '红冲', danger: true }))) return;
  try {
    await redStornoOrder(row.id);
    notifySuccess('已红冲，已生成红字单');
  } catch (e) {
    notifyError(e);
  }
  load();
}

async function onDelete(row) {
  if (!(await confirmAction({ title: `删除${K.noun}`, message: `确定删除${K.noun}「${row.docNo}」？删除后不可恢复${K.order ? '，已转出下游单据的订单系统会拒绝' : ''}。`, danger: true }))) return;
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
      :placeholder="`搜索 单号 / ${K.partnerLabel} / 备注 / 商品`"
      :groups="barGroups"
      :add-text="K.addText"
      :add-disabled="!canWrite"
      :add-tip="canWrite ? '' : K.deny"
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
        :table-key="K.tableKey"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="id"
        status-field="statusLabel"
        :status-tone="statusTone"
        selection
        :empty-text="emptyText"
        @row-click="onRowClick"
        @sort-change="onSort"
      >
        <template #col-docNo="{ row }">
          <el-link type="primary" underline="never" @click.stop="openOrder(row.id)">{{ row.docNo }}</el-link>
        </template>
        <template #col-seq="{ $index }">{{ (wide ? (page - 1) * pageSize : 0) + $index + 1 }}</template>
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
            <el-button v-if="K.convertTo && row.canConvert" class="zz-op" plain type="primary" :disabled="!canConvert" @click.stop="convertRef.open(row.id)">{{ K.convertText }}</el-button>
            <el-button v-if="row.phase === 'posted' && K.recall" class="zz-op" plain type="primary" :disabled="!canWrite" @click.stop="onRecall(row)">弃审</el-button>
            <el-button v-if="row.phase === 'posted' && K.recall" class="zz-op" plain type="danger" :disabled="!canWrite" @click.stop="onDelete(row)">删除</el-button>
            <el-button v-if="row.phase === 'posted' && !K.order" class="zz-op" plain type="danger" :disabled="!canWrite" @click.stop="onStorno(row)">红冲</el-button>
          </template>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !rows.length" class="so-total">加载中…</span>
      <span v-else class="so-total">
        合计（当前筛选 {{ totals.count }} 张）　{{ K.qtyLabel }} {{ qty(totals.totalQty) }}　{{ K.amtLabel }} {{ fmtMoney(totals.totalAmt) }}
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
        @current-change="onPage"
        @size-change="onSize"
      />
    </div>

    <ConvertDialog v-if="K.convertTo" ref="convertRef" :kind="props.kind" @done="load" />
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
