<script setup>
// 历史库存查询：按商品看出入库流水（期初 / 入库 / 出库 / 期末 + 逐笔变动前后库存）。
// 筛选条同其他列表：搜索框输入商品编号 / 名称 / 条码，日期、仓库收成标签，窄屏是一行 + 高级查询抽屉。
// 只含已过账、会动库存的单据（后端 sku-stock-history）；不写任何数据。
defineOptions({ name: 'StockHistory' });
import { computed, onActivated, onMounted, reactive, ref, watch } from 'vue';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { DATE_OPTIONS, buildGroupTags, presetRange, sanitizeSelection } from '@/components/list/filterBar';
import { fetchStockHistory } from '@/api/stockHistory';
import { fetchWarehouses, searchProducts } from '@/api/saleOrders';
import { STOCK_HISTORY_PAGE as P, isHistoryTruncated, pickHistorySku } from '@/api/adapters/stockHistory';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';

const auth = useAuthStore();
const wide = useIsWide();

const filters = reactive({ q: '' });
const bar = ref({ date: '', wh: '' });
const customRange = ref([]);
const whNames = ref([]);
const barGroups = computed(() => [
  { key: 'date', label: '日期', options: DATE_OPTIONS, custom: true },
  { key: 'wh', label: '仓库', options: whNames.value.map((n) => ({ value: n, label: n })) },
]);
{
  const saved = loadFilter(auth.user, P.tableKey) || {};
  const restored = sanitizeSelection([{ key: 'date', options: DATE_OPTIONS, custom: true }], { filters: saved.bar, range: saved.range });
  bar.value = { date: restored.filters.date || '', wh: typeof saved.bar?.wh === 'string' ? saved.bar.wh : '' };
  customRange.value = restored.range;
}
watch([bar, customRange], () => saveFilter(auth.user, P.tableKey, { bar: bar.value, range: customRange.value }), { deep: true });
const tags = computed(() => buildGroupTags(barGroups.value, bar.value, customRange.value));

const product = ref(null);
const candidates = ref([]);
const data = ref(null);
const loading = ref(false);
const loadError = ref('');
const hint = ref('');
let seq = 0;

const all = computed(() => (data.value ? data.value.rows : []));
const list = useClientPage(all, wide);
const { rows, page, pageSize } = list;
const truncated = computed(() => isHistoryTruncated(all.value));
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });

const columns = [
  { prop: 'date', label: '业务日期', width: 116, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'docName', label: '单据类型', width: 130, sortable: 'custom', card: 'sub' },
  { prop: 'docNo', label: '单据编号', width: 190, sortable: 'custom' },
  { prop: 'bizType', label: '出入', width: 80, align: 'center', sortable: 'custom' },
  { prop: 'warehouse', label: '仓库', width: 120, sortable: 'custom' },
  { prop: 'partner', label: '往来单位', minWidth: 140, sortable: 'custom' },
  { prop: 'qtyBefore', label: '变动前库存', width: 110, align: 'right', sortable: 'custom', formatter: (r) => qty(r.qtyBefore) },
  { prop: 'qtyIn', label: '入库数量', width: 100, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => (r.qtyIn ? qty(r.qtyIn) : '') },
  { prop: 'qtyOut', label: '出库数量', width: 100, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => (r.qtyOut ? qty(r.qtyOut) : '') },
  { prop: 'qtyAfter', label: '变动后库存', width: 110, align: 'right', sortable: 'custom', formatter: (r) => qty(r.qtyAfter) },
  { prop: 'confirmedBy', label: '审核人', width: 100, sortable: 'custom' },
  { prop: 'remark', label: '备注', minWidth: 160 },
];

const range = computed(() => (bar.value.date === 'custom' ? customRange.value : presetRange(bar.value.date)));

async function load() {
  if (!product.value) return;
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const d = await fetchStockHistory({ sku: product.value.sku, warehouse: bar.value.wh, range: range.value });
    if (my !== seq) return;
    data.value = d;
    list.clamp();
  } catch (e) {
    if (my !== seq) return;
    data.value = null;
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}

async function resolveProduct() {
  const q = filters.q.trim();
  hint.value = '';
  candidates.value = [];
  if (!q) {
    product.value = null;
    data.value = null;
    return;
  }
  loading.value = true;
  try {
    const hits = await searchProducts(q, 20);
    const one = pickHistorySku(hits, q);
    if (one) {
      product.value = one;
    } else {
      product.value = null;
      data.value = null;
      candidates.value = hits;
      hint.value = hits.length ? `找到 ${hits.length} 个商品，请点选要查询的一个` : `没有找到「${q}」对应的商品`;
    }
  } catch (e) {
    product.value = null;
    data.value = null;
    loadError.value = e.message;
  } finally {
    loading.value = false;
  }
}

let lastQ = '';
async function onSearch() {
  list.reset();
  loadError.value = '';
  const q = filters.q.trim();
  if (q !== lastQ || !product.value) {
    lastQ = q;
    await resolveProduct();
  }
  await load();
}
const pickCandidate = (p) => {
  product.value = p;
  candidates.value = [];
  hint.value = '';
  filters.q = p.sku;
  lastQ = p.sku;
  list.reset();
  load();
};
function clearTag(key) {
  bar.value = { ...bar.value, [key]: '' };
  if (key === 'date') customRange.value = [];
  onSearch();
}
function clearTags() {
  bar.value = { date: '', wh: '' };
  customRange.value = [];
  onSearch();
}
const onScan = (code) => {
  filters.q = code;
  onSearch();
};

const CSV_HEAD = ['业务日期', '单据类型', '单据编号', '出入', '仓库', '往来单位', '变动前库存', '入库数量', '出库数量', '变动后库存', '审核人', '备注'];
function onExport() {
  if (!all.value.length) return notifyError(new Error('请先查询出一个商品的流水再导出'));
  const rowsOut = list.sorted.value.map((r) => [r.date, r.docName, r.docNo, r.bizType, r.warehouse, r.partner, r.qtyBefore, r.qtyIn, r.qtyOut, r.qtyAfter, r.confirmedBy, r.remark]);
  downloadCsv(`${P.title}_${product.value.sku}_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, rowsOut);
  notifySuccess(`已导出 ${all.value.length} 笔`);
}

onMounted(async () => {
  try {
    whNames.value = (await fetchWarehouses()).map((w) => w.name).filter(Boolean);
  } catch (_) {
    whNames.value = [];
  }
});
onActivated(() => load());
useHotkeys({ F5: () => load() });
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="filters.q"
      v-model:filters="bar"
      v-model:range="customRange"
      placeholder="输入商品编号 / 名称 / 条码，回车查询"
      :groups="barGroups"
      :show-add="false"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
      @export="onExport"
      @scan="onScan"
    />

    <div v-if="data && product" class="sh-head">
      <div class="sh-name">
        <b>{{ data.name || product.name }}</b>
        <span class="sh-sku">{{ data.sku || product.sku }}<template v-if="data.unit"> · {{ data.unit }}</template></span>
      </div>
      <div class="sh-sum">
        <span>期初 <b>{{ qty(data.summary.opening) }}</b></span>
        <span>入库 <b class="in">{{ qty(data.summary.totalIn) }}</b></span>
        <span>出库 <b class="out">{{ qty(data.summary.totalOut) }}</b></span>
        <span>期末 <b>{{ qty(data.summary.closing) }}</b></span>
      </div>
    </div>
    <div v-if="candidates.length" class="sh-cands">
      <span class="sh-hint">{{ hint }}</span>
      <el-button v-for="p in candidates" :key="p.sku" class="sh-cand" plain @click="pickCandidate(p)">{{ p.sku }}　{{ p.name }}</el-button>
    </div>

    <div class="so-table">
      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <AppList
        :table-key="P.tableKey"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="id"
        :empty-text="product ? '当前筛选下这个商品没有出入库记录' : (hint || '请先在搜索框输入商品编号 / 名称，回车查询出入库流水')"
        @sort-change="list.onSort"
      >
        <template #col-bizType="{ row }">
          <el-tag :type="row.bizType === '入库' ? 'success' : row.bizType === '出库' ? 'warning' : 'info'" size="small" effect="plain">{{ row.bizType || '-' }}</el-tag>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else-if="!product" class="so-total">选择商品后显示流水</span>
      <span v-else class="so-total">
        共 {{ all.length }} 笔流水<template v-if="data">　入库合计 {{ qty(data.summary.totalIn) }}　出库合计 {{ qty(data.summary.totalOut) }}</template>
        <template v-if="truncated">　<em class="warn">仅显示最近 {{ all.length }} 笔，请缩小日期范围</em></template>
      </span>
      <LoadMore v-if="!wide" :shown="rows.length" :total="all.length" :loading="loading" @more="list.onMore" />
      <el-pagination
        v-else
        background
        :pager-count="7"
        layout="total, sizes, prev, pager, next, jumper"
        :page-sizes="[20, 50, 100]"
        :page-size="pageSize"
        :total="all.length"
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
.sh-head { flex-shrink: 0; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--zz-space-8) var(--zz-space-16); padding: var(--zz-space-8) var(--zz-page-pad-x); border-bottom: 1px solid var(--zz-border); }
.sh-name { font-size: var(--zz-fs-14); }
.sh-sku { margin-left: var(--zz-space-8); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.sh-sum { display: flex; flex-wrap: wrap; gap: var(--zz-space-16); font-size: var(--zz-fs-13); color: var(--zz-text-secondary); font-variant-numeric: tabular-nums; }
.sh-sum b { color: var(--zz-text); }
.sh-sum b.in { color: var(--zz-success-text, #2e7d32); }
.sh-sum b.out { color: var(--zz-warn-text); }
.sh-cands { flex-shrink: 0; display: flex; flex-wrap: wrap; align-items: center; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-page-pad-x); border-bottom: 1px solid var(--zz-border); }
.sh-hint { font-size: var(--zz-fs-13); color: var(--zz-warn-text); }
.sh-cand { margin: 0; font-size: var(--zz-fs-12); }
</style>
