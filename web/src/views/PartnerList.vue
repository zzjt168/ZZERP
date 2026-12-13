<script setup>
// 客户 / 供应商资料（kind 决定）：前端持有整批往来（后端 /api/erp/partners 无分页），搜索 / 筛选 / 排序 / 翻页都在前端；
// 形态同商品页：≥1024 表格 + 分页，<1024 默认表格 + 一行筛选条 + 高级查询抽屉。
import { computed, nextTick, onActivated, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { buildGroupTags } from '@/components/list/filterBar';
import { fetchPartners } from '@/api/partners';
import {
  OWE_OPTIONS,
  categoriesOf,
  filterPartners,
  partnerPage,
  summarizeOwe,
  summarizePartners,
} from '@/api/adapters/partner';
import { DOC_KINDS } from '@/api/adapters/saleOrder';
import { matchKeyword } from '@/utils/tableSort';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import PartnerFormDialog from './partner/PartnerFormDialog.vue';
import PartnerMobile from './partner/PartnerMobile.vue';

const props = defineProps({ kind: { type: String, default: 'customer' } });
const P = partnerPage(props.kind);
const MEMORY_KEY = P.tableKey;
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const wide = useIsWide();

const D = DOC_KINDS[P.docKind];
const canWrite = computed(() => auth.can(P.writePerm));
const canDoc = computed(() => auth.can(D.writePerm));

const keyword = ref('');
const book = ref([]);
const all = ref([]);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const barGroups = [
  { key: 'kind', label: '类型', options: P.filterKinds },
  { key: 'owe', label: P.oweLabel, options: OWE_OPTIONS },
];
const bar = ref({ kind: '', owe: '' });
{
  const saved = loadFilter(auth.user, MEMORY_KEY) || {};
  const ok = (g, v) => (barGroups.find((x) => x.key === g).options.some((o) => o.value === v) ? v : '');
  bar.value = { kind: ok('kind', saved.kind), owe: ok('owe', saved.owe) };
}
watch(bar, () => saveFilter(auth.user, MEMORY_KEY, { ...bar.value }), { deep: true });
const tags = computed(() => buildGroupTags(barGroups, bar.value));

// 窄屏「分类」筛选（管家婆同款）；回到宽屏即清掉，免得表格被看不见的条件过滤
const category = ref('');
watch(wide, (w) => w && (category.value = ''));
const categories = computed(() => categoriesOf(all.value));

const filtered = computed(() =>
  filterPartners(all.value, { ...bar.value, category: category.value }).filter((p) => matchKeyword(p, keyword.value, ['name', 'contact', 'phone', 'note'])),
);
const list = useClientPage(filtered, wide);
const totals = computed(() => summarizePartners(filtered.value));
const oweSummary = computed(() => summarizeOwe(filtered.value));

// 窄屏默认按应收（应付）从高到低；点排序钮在高 / 低间切换
if (!wide.value) list.onSort({ prop: 'balance', order: 'descending' });
const sortOrder = computed({
  get: () => (list.sort.prop === 'balance' ? list.sort.order : ''),
  set: (o) => list.onSort({ prop: 'balance', order: o === 'asc' ? 'ascending' : 'descending' }),
});
const switchKind = () => router.push(P.kind === 'customer' ? '/suppliers' : '/customers');
const emptyText = computed(() =>
  keyword.value || tags.value.length ? `没有符合条件的${P.label}，可点「高级查询」→「重置」` : `暂无${P.label}，点右上角「新增${P.label}」建档`,
);

const columns = [
  { prop: 'name', label: `${P.label}名称`, minWidth: 200, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'contact', label: '联系人', width: 100, sortable: 'custom' },
  { prop: 'phone', label: '电话', width: 130, sortable: 'custom', card: 'sub' },
  { prop: 'kindLabel', label: '类型', width: 80, align: 'center', sortable: 'custom' },
  { prop: 'balance', label: P.balanceLabel, width: 130, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => fmtMoney(r.balance) },
  { prop: 'note', label: '备注', minWidth: 160 },
  { prop: 'createdAt', label: '建档日期', width: 110, sortable: 'custom' },
  { prop: 'ops', label: '操作', width: 170, locked: 'right', className: 'col-ops', noTooltip: true },
];

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchPartners(P.kind);
    if (my !== seq) return;
    book.value = r.book;
    all.value = r.rows;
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
}
function clearTag(key) {
  bar.value = { ...bar.value, [key]: '' };
  onSearch();
}
function clearTags() {
  bar.value = { kind: '', owe: '' };
  onSearch();
}

const formRef = ref(null);
const openNew = () => {
  if (!canWrite.value) return notifyError(new Error(P.deny));
  formRef.value.open();
};
const openEdit = (row) => formRef.value.open(row);
const openDoc = (row) => router.push({ path: D.newPath, query: { partner: row.name } });

const CSV_HEAD = [`${P.label}名称`, '联系人', '电话', '类型', P.balanceLabel, '备注', '建档日期'];
const csvRow = (r) => [r.name, r.contact, r.phone, r.kindLabel, r.balance, r.note, r.createdAt];
function onExportPicked(picked) {
  downloadCsv(`${P.label}资料_所选${picked.length}户_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, picked.map(csvRow));
  notifySuccess(`已导出所选 ${picked.length} 户`);
}
function onExport() {
  if (!filtered.value.length) return notifyError(new Error(`当前没有可导出的${P.label}`));
  downloadCsv(`${P.label}资料_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, list.sorted.value.map(csvRow));
  notifySuccess(`已导出 ${filtered.value.length} 户`);
}

// 侧栏「+」/ 首页卡片：带 ?add=1 进来，直接弹新增客户
function consumeQuickAdd() {
  if (route.path !== P.listPath || route.query.add !== '1') return;
  router.replace({ path: P.listPath });
  nextTick(openNew);
}
watch(() => route.query.add, consumeQuickAdd);

// 首页搜索「搜客户」：带 ?q= 进来，填入搜索框后清掉参数
function consumeQuery() {
  const q = route.query.q;
  if (route.path !== P.listPath || typeof q !== 'string' || !q) return;
  keyword.value = q;
  router.replace({ path: P.listPath });
  onSearch();
}
watch(() => route.query.q, consumeQuery);

onActivated(() => {
  load();
  consumeQuickAdd();
  consumeQuery();
});

useHotkeys({
  F1: () => (canWrite.value ? openNew() : false),
  F5: () => load(),
});

const { rows, page, pageSize } = list;
</script>

<template>
  <div class="so">
    <PartnerMobile
      v-if="!wide"
      v-model:keyword="keyword"
      v-model:category="category"
      v-model:filters="bar"
      v-model:sort-order="sortOrder"
      :page="P"
      :rows="rows"
      :total="totals.count"
      :summary="oweSummary"
      :loading="loading"
      :load-error="loadError"
      :categories="categories"
      :groups="barGroups"
      :can-write="canWrite"
      :empty-text="emptyText"
      @search="onSearch"
      @add="openNew"
      @open="openEdit"
      @more="list.onMore"
      @switch-kind="switchKind"
      @export="onExportPicked"
      @retry="load"
    />
    <template v-else>
    <ListFilterBar
      v-model:keyword="keyword"
      v-model:filters="bar"
      :placeholder="`搜索 ${P.label}名称 / 联系人 / 电话 / 备注`"
      :groups="barGroups"
      :add-text="`新增${P.label}`"
      :add-disabled="!canWrite"
      :add-tip="canWrite ? '' : P.deny"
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
        :table-key="P.tableKey"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="id"
        selection
        :empty-text="emptyText"
        @row-click="openEdit"
        @sort-change="list.onSort"
      >
        <template #col-name="{ row }">
          <el-link type="primary" underline="never" @click.stop="openEdit(row)">{{ row.name }}</el-link>
        </template>
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-phone="{ row }">
          <a v-if="row.phone" class="cl-tel" :href="`tel:${row.phone}`" @click.stop>{{ row.phone }}</a>
        </template>
        <template #col-balance="{ row }">
          <span :class="{ 'cl-owe': row.balance > 0.005 }">{{ fmtMoney(row.balance) }}</span>
        </template>
        <template #batch="{ rows: picked }">
          <el-button class="zz-op" plain type="primary" @click="onExportPicked(picked)">导出所选</el-button>
        </template>
        <template #col-ops="{ row }">
          <el-button class="zz-op" plain type="primary" :disabled="!canDoc" @click.stop="openDoc(row)">开单</el-button>
          <el-button class="zz-op" plain type="primary" @click.stop="openEdit(row)">{{ canWrite ? '编辑' : '详情' }}</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">合计（当前筛选 {{ totals.count }} 户）　{{ P.oweTotal }} {{ fmtMoney(totals.owe) }}</span>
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
    </template>

    <PartnerFormDialog ref="formRef" :kind="P.kind" :book="book" :can-write="canWrite" @saved="load" />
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
.cl-tel { color: var(--zz-primary); text-decoration: none; }
.cl-owe { color: var(--zz-danger); font-weight: 600; }
</style>
