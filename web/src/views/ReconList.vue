<script setup>
// 客户对账 / 供应商对账（kind 决定）：往来余额总表（只读），前端持有整批、搜索 / 余额筛选 / 排序 / 翻页都在前端。
// 点行看对账明细（该往来已过账单据流水 + 累计余额）。形态同销售订单：≥1024 表格 + 分页，<1024 表格 + 一行筛选条 + 高级查询抽屉。
import { computed, onActivated, ref, watch } from 'vue';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { buildGroupTags } from '@/components/list/filterBar';
import { fetchBalanceRows } from '@/api/arap';
import { BALANCE_OPTIONS, filterBalances, reconKind, summarizeBalances } from '@/api/adapters/arap';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import StatementDialog from './recon/StatementDialog.vue';

const props = defineProps({ kind: { type: String, default: 'customer' } });
const K = reconKind(props.kind);
const auth = useAuthStore();
const wide = useIsWide();

const keyword = ref('');
const all = ref([]);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const barGroups = [{ key: 'state', label: '余额', options: BALANCE_OPTIONS }];
const bar = ref({ state: '' });
{
  const saved = loadFilter(auth.user, K.tableKey) || {};
  bar.value = { state: BALANCE_OPTIONS.some((o) => o.value === saved.state) ? saved.state : '' };
}
watch(bar, () => saveFilter(auth.user, K.tableKey, { ...bar.value }), { deep: true });
const tags = computed(() => buildGroupTags(barGroups, bar.value));

const filtered = computed(() => filterBalances(all.value, { q: keyword.value, state: bar.value.state }));
const list = useClientPage(filtered, wide);
const { rows, page, pageSize } = list;
const totals = computed(() => summarizeBalances(filtered.value));
const emptyText = computed(() => (keyword.value || tags.value.length ? `没有符合条件的${K.partnerLabel}，可点「高级查询」→「重置」` : `暂无${K.partnerLabel}往来记录`));

const columns = [
  { prop: 'name', label: `${K.partnerLabel}名称`, minWidth: 200, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'contact', label: '联系人', width: 110, sortable: 'custom' },
  { prop: 'phone', label: '电话', width: 130, sortable: 'custom' },
  { prop: 'debit', label: K.debitLabel, width: 140, align: 'right', sortable: 'custom', formatter: (r) => fmtMoney(r.debit) },
  { prop: 'credit', label: K.creditLabel, width: 140, align: 'right', sortable: 'custom', formatter: (r) => fmtMoney(r.credit) },
  { prop: 'balance', label: K.balanceLabel, width: 140, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => fmtMoney(r.balance) },
  { prop: 'ops', label: '操作', width: 100, locked: 'right', className: 'col-ops', noTooltip: true },
];

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchBalanceRows(K.kind);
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

const onSearch = () => list.reset();
function clearTag(key) {
  bar.value = { ...bar.value, [key]: '' };
  onSearch();
}
function clearTags() {
  bar.value = { state: '' };
  onSearch();
}

const stmtRef = ref(null);
const openRow = (row) => stmtRef.value.open(row);

const CSV_HEAD = [`${K.partnerLabel}名称`, '联系人', '电话', K.debitLabel, K.creditLabel, K.balanceLabel];
const csvRow = (r) => [r.name, r.contact, r.phone, r.debit, r.credit, r.balance];
function onExportPicked(sel) {
  downloadCsv(`${K.title}_所选${sel.length}户_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, sel.map(csvRow));
  notifySuccess(`已导出所选 ${sel.length} 户`);
}
function onExport() {
  if (!filtered.value.length) return notifyError(new Error(`当前没有可导出的${K.partnerLabel}`));
  downloadCsv(`${K.title}_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, list.sorted.value.map(csvRow));
  notifySuccess(`已导出 ${filtered.value.length} 户`);
}

onActivated(load);
useHotkeys({ F5: () => load() });
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="keyword"
      v-model:filters="bar"
      :placeholder="`搜索 ${K.partnerLabel}名称 / 联系人 / 电话`"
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
        :table-key="K.tableKey"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="id"
        selection
        :empty-text="emptyText"
        @row-click="openRow"
        @sort-change="list.onSort"
      >
        <template #col-name="{ row }">
          <el-link type="primary" underline="never" @click.stop="openRow(row)">{{ row.name }}</el-link>
        </template>
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-debit="{ row }">{{ fmtMoney(row.debit) }}</template>
        <template #col-credit="{ row }">{{ fmtMoney(row.credit) }}</template>
        <template #col-balance="{ row }"><span :class="{ 'rc-owe': row.balance > 0.005, 'rc-pre': row.balance < -0.005 }">{{ fmtMoney(row.balance) }}</span></template>
        <template #batch="{ rows: sel }">
          <el-button class="zz-op" plain type="primary" @click="onExportPicked(sel)">导出所选</el-button>
        </template>
        <template #col-ops="{ row }">
          <el-button class="zz-op" plain type="primary" @click.stop="openRow(row)">对账明细</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">合计（当前筛选 {{ totals.count }} 户）　{{ K.debitLabel }} {{ fmtMoney(totals.debit) }}　{{ K.creditLabel }} {{ fmtMoney(totals.credit) }}　{{ K.balanceLabel }} {{ fmtMoney(totals.balance) }}</span>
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

    <StatementDialog ref="stmtRef" :kind="props.kind" />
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
.rc-owe { color: var(--zz-danger); font-weight: 600; }
.rc-pre { color: var(--zz-success-text); }
</style>
