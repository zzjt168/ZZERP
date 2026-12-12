<script>
export default { name: 'OverdueArap' };
</script>

<script setup>
// 超期应收应付查询（只读）：对象（应收客户 / 应付供应商，默认两者）× 视图（按往来 / 按单据）× 账龄（默认 ≥30 天）。
// 后端 partner-aging（按往来）/ overdue-bills（按单据，往来方 FIFO 抵扣收付款后的未结金额）。
import { computed, onActivated, ref, watch } from 'vue';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { buildGroupTags } from '@/components/list/filterBar';
import { fetchOverdue } from '@/api/arap';
import {
  OVERDUE_DAYS_OPTIONS,
  OVERDUE_SIDE_OPTIONS,
  OVERDUE_VIEW_OPTIONS,
  overdueDays,
  summarizeOverdue,
} from '@/api/adapters/arap';
import { matchKeyword } from '@/utils/tableSort';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';

const MEMORY_KEY = 'overdue-arap';
const auth = useAuthStore();
const wide = useIsWide();

const keyword = ref('');
const all = ref([]);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const barGroups = [
  { key: 'side', label: '对象', options: OVERDUE_SIDE_OPTIONS },
  { key: 'view', label: '视图', options: OVERDUE_VIEW_OPTIONS },
  { key: 'days', label: '账龄', options: OVERDUE_DAYS_OPTIONS },
];
const bar = ref({ side: '', view: '', days: '' });
{
  const saved = loadFilter(auth.user, MEMORY_KEY) || {};
  const ok = (g, v) => (barGroups.find((x) => x.key === g).options.some((o) => o.value === v) ? v : '');
  bar.value = { side: ok('side', saved.side), view: ok('view', saved.view), days: ok('days', saved.days) };
}
watch(bar, () => saveFilter(auth.user, MEMORY_KEY, { ...bar.value }), { deep: true });
const tags = computed(() => buildGroupTags(barGroups, bar.value));

const isBill = computed(() => bar.value.view === 'bill');
const days = computed(() => overdueDays(bar.value.days));
const kinds = computed(() => (bar.value.side ? [bar.value.side] : ['customer', 'supplier']));

const filtered = computed(() => all.value.filter((r) => matchKeyword(r, keyword.value, ['name', 'docNo', 'contact', 'phone'])));
const list = useClientPage(filtered, wide);
const { rows, page, pageSize } = list;
const totals = computed(() => summarizeOverdue(filtered.value));
const emptyText = computed(() => (keyword.value ? '没有符合条件的记录' : `没有账龄 ≥${days.value} 天且仍有余额的${isBill.value ? '单据' : '往来'}`));

const partnerCols = [
  { prop: 'side', label: '类型', width: 80, align: 'center', sortable: 'custom' },
  { prop: 'name', label: '往来单位', minWidth: 200, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'contact', label: '联系人', width: 110, sortable: 'custom' },
  { prop: 'phone', label: '电话', width: 130, sortable: 'custom' },
  { prop: 'balance', label: '余额', width: 130, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => fmtMoney(r.balance) },
  { prop: 'lastDate', label: '最近单据日', width: 120, sortable: 'custom' },
  { prop: 'age', label: '账龄（天）', width: 110, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => `${r.age} 天` },
  { prop: 'bucket', label: '账龄区间', width: 120, sortable: 'custom' },
];
const billCols = [
  { prop: 'docNo', label: '单据编号', width: 180, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'side', label: '类型', width: 80, align: 'center', sortable: 'custom' },
  { prop: 'typeLabel', label: '单据类型', width: 110, sortable: 'custom' },
  { prop: 'name', label: '往来单位', minWidth: 200, sortable: 'custom', card: 'sub' },
  { prop: 'docDate', label: '业务日期', width: 116, sortable: 'custom' },
  { prop: 'totalAmt', label: '单据金额', width: 120, align: 'right', sortable: 'custom', formatter: (r) => fmtMoney(r.totalAmt) },
  { prop: 'dueDate', label: '到期日', width: 116, sortable: 'custom' },
  { prop: 'unsettled', label: '未结算金额', width: 130, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => fmtMoney(r.unsettled) },
  { prop: 'age', label: '账龄（天）', width: 110, align: 'right', sortable: 'custom', formatter: (r) => `${r.age} 天` },
  { prop: 'createdBy', label: '制单人', width: 100, sortable: 'custom' },
];
const columns = computed(() => (isBill.value ? billCols : partnerCols));
const tableKey = computed(() => (isBill.value ? 'overdue-bill' : 'overdue-partner'));

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    loadedKey = queryKey();
    const r = await fetchOverdue({ kinds: kinds.value, view: bar.value.view, days: days.value });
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

// 对象 / 视图 / 账龄变了才重新取数；搜索框只在前端过滤
let loadedKey = '';
const queryKey = () => JSON.stringify([kinds.value, bar.value.view, days.value]);
function onSearch() {
  list.reset();
  if (queryKey() !== loadedKey) load();
}
function clearTag(key) {
  bar.value = { ...bar.value, [key]: '' };
  onSearch();
}
function clearTags() {
  bar.value = { side: '', view: '', days: '' };
  onSearch();
}

const head = () => (isBill.value ? ['类型', '单据类型', '单据编号', '往来单位', '业务日期', '单据金额', '到期日', '未结算金额', '账龄（天）', '制单人'] : ['类型', '往来单位', '联系人', '电话', '余额', '最近单据日', '账龄（天）', '账龄区间']);
const csvRow = (r) => (isBill.value ? [r.side, r.typeLabel, r.docNo, r.name, r.docDate, r.totalAmt, r.dueDate, r.unsettled, r.age, r.createdBy] : [r.side, r.name, r.contact, r.phone, r.balance, r.lastDate, r.age, r.bucket]);
const fileTag = () => `超期应收应付${isBill.value ? '(按单据)' : '(按往来)'}_账龄${days.value}天`;
function onExportPicked(sel) {
  downloadCsv(`${fileTag()}_所选${sel.length}条_${new Date().toISOString().slice(0, 10)}.csv`, head(), sel.map(csvRow));
  notifySuccess(`已导出所选 ${sel.length} 条`);
}
function onExport() {
  if (!filtered.value.length) return notifyError(new Error('当前没有可导出的记录'));
  downloadCsv(`${fileTag()}_${new Date().toISOString().slice(0, 10)}.csv`, head(), list.sorted.value.map(csvRow));
  notifySuccess(`已导出 ${filtered.value.length} 条`);
}

onActivated(load);
useHotkeys({ F5: () => load() });
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="keyword"
      v-model:filters="bar"
      placeholder="搜索 往来单位 / 单据编号 / 联系人 / 电话"
      :groups="barGroups"
      :show-add="false"
      :show-scan="false"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
      @export="onExport"
    />

    <div class="so-table">
      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <AppList
        :key="tableKey"
        :table-key="tableKey"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="key"
        selection
        :table-click="false"
        :empty-text="emptyText"
        @sort-change="list.onSort"
      >
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-side="{ row }"><span :class="row.kind === 'supplier' ? 'od-pay' : 'od-recv'">{{ row.side }}</span></template>
        <template #col-balance="{ row }"><span class="od-amt">{{ fmtMoney(row.balance) }}</span></template>
        <template #col-unsettled="{ row }"><span class="od-amt">{{ fmtMoney(row.unsettled) }}</span></template>
        <template #col-totalAmt="{ row }">{{ fmtMoney(row.totalAmt) }}</template>
        <template #col-age="{ row }">{{ row.age }} 天</template>
        <template #batch="{ rows: sel }">
          <el-button class="zz-op" plain type="primary" @click="onExportPicked(sel)">导出所选</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">
        账龄 ≥{{ days }} 天　共 {{ totals.count }} 条
        <template v-if="kinds.includes('customer')">　应收 {{ fmtMoney(totals.recv) }}</template>
        <template v-if="kinds.includes('supplier')">　应付 {{ fmtMoney(totals.pay) }}</template>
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
.od-recv { color: var(--zz-info-text); }
.od-pay { color: var(--zz-warn-text); }
.od-amt { color: var(--zz-danger); font-weight: 600; }
</style>
