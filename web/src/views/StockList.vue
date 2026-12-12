<script>
export default { name: 'Stock' };
</script>

<script setup>
// 库存查询（只读）：后端 /api/erp/inventory 给「商品 × 仓库」全量，搜索 / 状态 / 仓库 / 排序 / 翻页都在前端。
// 形态同销售订单：≥1024 表格 + 分页，<1024 默认表格 + 一行筛选条 + 高级查询抽屉。
import { computed, onActivated, ref, watch } from 'vue';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { buildGroupTags } from '@/components/list/filterBar';
import { buildPickerTags } from '@/components/list/pickSheet';
import { fetchStock } from '@/api/stock';
import { STOCK_STATE_OPTIONS, filterStock, summarizeStock } from '@/api/adapters/stock';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';

const MEMORY_KEY = 'stock';
const auth = useAuthStore();
const wide = useIsWide();

const keyword = ref('');
const all = ref([]);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const barGroups = [{ key: 'state', label: '状态', options: STOCK_STATE_OPTIONS }];
const bar = ref({ state: '' });
const picked = ref({ wh: [] });
{
  const saved = loadFilter(auth.user, MEMORY_KEY) || {};
  bar.value = { state: STOCK_STATE_OPTIONS.some((o) => o.value === saved.state) ? saved.state : '' };
  picked.value = { wh: Array.isArray(saved.wh) ? saved.wh.filter((v) => typeof v === 'string') : [] };
}
watch([bar, picked], () => saveFilter(auth.user, MEMORY_KEY, { state: bar.value.state, wh: picked.value.wh }), { deep: true });

const whOptions = computed(() => {
  const set = new Set([...all.value.map((r) => r.warehouse), ...picked.value.wh]);
  return [...set].filter(Boolean).sort().map((v) => ({ value: v, label: v }));
});
const pickers = computed(() => [{ key: 'wh', label: '仓库', title: '选择仓库（可多选）', options: whOptions.value }]);
const tags = computed(() => [...buildGroupTags(barGroups, bar.value), ...buildPickerTags(pickers.value, picked.value)]);

const filtered = computed(() => filterStock(all.value, { q: keyword.value, state: bar.value.state, warehouses: picked.value.wh }));
const list = useClientPage(filtered, wide);
const { rows, page, pageSize } = list;
const totals = computed(() => summarizeStock(filtered.value));
const emptyText = computed(() =>
  keyword.value || tags.value.length ? '没有符合条件的库存，可点「高级查询」→「重置」' : '暂无库存记录（只显示有库存或有订单占用的商品）',
);
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });

const columns = computed(() => [
  { prop: 'sku', label: '商品编号', width: 170, locked: 'left', sortable: 'custom' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'name', label: '商品名称', minWidth: 240, sortable: 'custom', card: 'title' },
  { prop: 'warehouse', label: '仓库', width: 120, sortable: 'custom', card: 'sub' },
  { prop: 'unit', label: '单位', width: 80, sortable: 'custom' },
  { prop: 'qty', label: '库存数量', width: 120, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => qty(r.qty) },
  { prop: 'reserved', label: '订单占用', width: 110, align: 'right', sortable: 'custom' },
  { prop: 'available', label: '可用库存', width: 120, align: 'right', sortable: 'custom' },
  ...(auth.canViewCost
    ? [
        { prop: 'cost', label: '成本单价', width: 120, align: 'right', sortable: 'custom' },
        { prop: 'value', label: '库存金额', width: 130, align: 'right', sortable: 'custom' },
      ]
    : []),
]);

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchStock();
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
  if (key === 'wh') picked.value = { wh: [] };
  else bar.value = { ...bar.value, [key]: '' };
  onSearch();
}
function clearTags() {
  bar.value = { state: '' };
  picked.value = { wh: [] };
  onSearch();
}
const onScan = (code) => {
  keyword.value = code;
  onSearch();
};

const head = () => ['商品编号', '商品名称', '仓库', '单位', '库存数量', '订单占用', '可用库存', ...(auth.canViewCost ? ['成本单价', '库存金额'] : [])];
const csvRow = (r) => [r.sku, r.name, r.warehouse, r.unit, r.qty, r.reserved, r.available, ...(auth.canViewCost ? [r.cost, r.value] : [])];
function onExportPicked(rowsPicked) {
  downloadCsv(`库存查询_所选${rowsPicked.length}条_${new Date().toISOString().slice(0, 10)}.csv`, head(), rowsPicked.map(csvRow));
  notifySuccess(`已导出所选 ${rowsPicked.length} 条`);
}
function onExport() {
  if (!filtered.value.length) return notifyError(new Error('当前没有可导出的库存'));
  downloadCsv(`库存查询_${new Date().toISOString().slice(0, 10)}.csv`, head(), list.sorted.value.map(csvRow));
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
      v-model:picked="picked"
      :pickers="pickers"
      placeholder="搜索 商品编号 / 名称 / 仓库"
      :groups="barGroups"
      :show-add="false"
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
        table-key="stock"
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
        <template #col-qty="{ row }"><span :class="{ 'sk-neg': row.qty < 0 }">{{ qty(row.qty) }}</span></template>
        <template #col-reserved="{ row }">{{ qty(row.reserved) }}</template>
        <template #col-available="{ row }"><span :class="{ 'sk-neg': row.available < 0 }">{{ qty(row.available) }}</span></template>
        <template #col-cost="{ row }">{{ fmtMoney(row.cost) }}</template>
        <template #col-value="{ row }">{{ fmtMoney(row.value) }}</template>
        <template #batch="{ rows: sel }">
          <el-button class="zz-op" plain type="primary" @click="onExportPicked(sel)">导出所选</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">
        合计（当前筛选 {{ totals.count }} 条 / {{ totals.skus }} 种商品）　库存数量 {{ qty(totals.qty) }}　订单占用 {{ qty(totals.reserved) }}<template v-if="auth.canViewCost">　库存金额 {{ fmtMoney(totals.value) }}</template>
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
.sk-neg { color: var(--zz-danger); font-weight: 600; }
</style>
