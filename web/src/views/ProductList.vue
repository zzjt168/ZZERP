<script>
export default { name: 'Goods' };
</script>

<script setup>
import { computed, nextTick, onActivated, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { fetchCategoryTree, fetchProductsByNodes, fetchAllProducts, deleteProduct } from '@/api/products';
import { STOCK_ORDERS, editState, findCategory } from '@/api/adapters/product';
import { fetchWarehouses } from '@/api/saleOrders';
import { useAuthStore } from '@/stores/auth';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { mergePage } from '@/components/list/loadMore';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import ProductFormDialog from './product/ProductFormDialog.vue';
import ProductDetailDialog from './product/ProductDetailDialog.vue';
import ProductMobile from './product/ProductMobile.vue';

const PAGE_SIZE = 20;
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const wide = useIsWide();
const MEMORY_KEY = 'products';

const treeRef = ref(null);
const categories = ref([]);
const treeData = computed(() => [{ id: 'all', label: '全部商品', children: categories.value }]);
const currentNode = ref({ id: 'all', label: '全部商品' });
// 分类树复选框多选：勾选 ≥1 个分类时按勾选过滤（≥2 个走前端并集），无勾选回到「点节点」单选
const checkedNodes = ref([]);
const activeNodes = computed(() => (checkedNodes.value.length ? checkedNodes.value : currentNode.value.id === 'all' ? [] : [currentNode.value]));

const keyword = ref('');
// 窄屏专用查询条件（管家婆「仓库 / 库存排序 / 筛选」）；回到宽屏即清掉，免得表格被看不见的条件过滤
const warehouse = ref('');
const warehouses = ref([]);
const stockOrder = ref('');
const includeStopped = ref(false);
const stockSum = ref(0);
const stockValue = ref(null);
const page = ref(1);
const rows = ref([]);
const total = ref(0);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const canWrite = computed(() => auth.can('erp.products.write') || auth.can('erp.archives.write'));
const stateOf = (row) => editState(row, canWrite.value);
const addState = computed(() =>
  canWrite.value ? { disabled: false, tip: '新增泽众自有商品' } : { disabled: true, tip: '无商品建档权限' },
);

async function load() {
  const my = ++seq;
  // 窄屏「加载更多」：第 2 页起追加到已有卡片后面；宽屏翻页始终整页替换
  const append = !wide.value && page.value > 1;
  loading.value = true;
  loadError.value = '';
  try {
    const m = !wide.value;
    const r = await fetchProductsByNodes({
      q: keyword.value,
      nodes: activeNodes.value,
      page: page.value,
      pageSize: PAGE_SIZE,
      warehouse: m ? warehouse.value : '',
      order: m && stockOrder.value ? STOCK_ORDERS[stockOrder.value] : '',
      includeStopped: m && includeStopped.value,
    });
    if (my !== seq) return;
    rows.value = mergePage(rows.value, r.rows, append ? page.value : 1);
    total.value = r.total;
    stockSum.value = r.stockSum;
    stockValue.value = r.stockValue;
  } catch (e) {
    if (my !== seq) return;
    if (append) page.value -= 1;
    else {
      rows.value = [];
      total.value = 0;
    }
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}

function onNodeClick(node) {
  if (checkedNodes.value.length) {
    checkedNodes.value = [];
    treeRef.value && treeRef.value.setCheckedKeys([]);
  }
  currentNode.value = node;
  page.value = 1;
  load();
}

function onNodeCheck() {
  checkedNodes.value = treeRef.value ? treeRef.value.getCheckedNodes() : [];
  currentNode.value = treeData.value[0];
  treeRef.value && treeRef.value.setCurrentKey(null);
  page.value = 1;
  load();
}

function onSearch() {
  const id = filters.value.cat;
  const hit = id ? categories.value.find((c) => String(c.id) === id) : null;
  if (!hit && currentNode.value.id !== 'all' && !wide.value) currentNode.value = treeData.value[0];
  else if (hit) currentNode.value = hit;
  page.value = 1;
  load();
}

function onPage(p) {
  page.value = p;
  load();
}
// 增删改 / F5 之后重取：窄屏累计列表回到第 1 段，宽屏停留当前页
function reload() {
  if (!wide.value) page.value = 1;
  load();
}
function onMore() {
  page.value += 1;
  load();
}

// 顶部回显：当前生效的分类（树勾选 / 点节点 / 窄屏标签），点标签清除
const tags = computed(() =>
  activeNodes.value.length ? [{ key: 'cat', label: '分类', text: activeNodes.value.map((n) => n.label).join('、') }] : [],
);
function clearTags() {
  filters.value = { cat: '' };
  checkedNodes.value = [];
  currentNode.value = treeData.value[0];
  if (treeRef.value) {
    treeRef.value.setCheckedKeys([]);
    treeRef.value.setCurrentKey('all');
  }
  page.value = 1;
  load();
}

const formRef = ref(null);
const detailRef = ref(null);

async function onDelete(row) {
  if (!(await confirmAction({ title: '删除商品', message: `确定删除商品「${row.name}」？有库存或已被单据引用时系统会拒绝。`, danger: true }))) return;
  try {
    await deleteProduct(row.id);
    notifySuccess('已删除');
    reload();
  } catch (e) {
    notifyError(e);
  }
}

const exporting = ref(false);

const csvHead = () => ['商品编号', '名称', '分类', '单位', ...(auth.canViewCost ? ['采购价'] : []), '销售价', '库存'];
const csvRow = (p) => [p.code, p.name, p.category, p.unit, ...(auth.canViewCost ? [p.costPrice] : []), p.salePrice, p.stock];
function onExportPicked(picked) {
  downloadCsv(`商品资料_所选${picked.length}条_${new Date().toISOString().slice(0, 10)}.csv`, csvHead(), picked.map(csvRow));
  notifySuccess(`已导出所选 ${picked.length} 条`);
}

async function onExport() {
  exporting.value = true;
  try {
    const nodes = activeNodes.value;
    const all = nodes.length > 1
      ? (await fetchProductsByNodes({ q: keyword.value, nodes, page: 1, pageSize: 1e9 })).rows
      : await fetchAllProducts({ q: keyword.value, node: nodes[0] });
    downloadCsv(`商品资料_${new Date().toISOString().slice(0, 10)}.csv`, csvHead(), all.map(csvRow));
    notifySuccess(`已导出 ${all.length} 条`);
  } catch (e) {
    notifyError(e);
  } finally {
    exporting.value = false;
  }
}

// 表格列：编号左锁、操作右 sticky；本页内排序（后端商品列表无排序参数，排序只作用于当前页）
const columns = computed(() => [
  { prop: 'code', label: '商品编号', width: 180, locked: 'left', sortable: true },
  { prop: 'name', label: '名称', minWidth: 260, sortable: true, noTooltip: true, card: 'title' },
  { prop: 'category', label: '分类', width: 140, sortable: true },
  { prop: 'unit', label: '单位', width: 90, sortable: true },
  { prop: 'costPrice', label: '采购价', width: 110, align: 'right', sortable: auth.canViewCost },
  { prop: 'salePrice', label: '销售价', width: 110, align: 'right', sortable: true, card: 'sub', formatter: (r) => fmtMoney(r.salePrice) },
  { prop: 'stock', label: '库存', width: 110, align: 'right', sortable: true, card: 'sub', formatter: (r) => qty(r.stock) },
  { prop: 'ops', label: '操作', width: 240, locked: 'right', className: 'col-ops', noTooltip: true },
]);

// F1 新增商品 / F5 只刷新本标签数据
useHotkeys({
  F1: () => (addState.value.disabled ? false : formRef.value.open()),
  F5: () => reload(),
});

const listRows = computed(() =>
  rows.value.map((r) => ({ ...r, sourceLabel: r.source === 'gjp' ? '同步' : '自建' })),
);
const sourceTone = (row) => (row.source === 'gjp' ? 'info' : 'success');

// 窄屏没有左侧分类树：「分类」一个按钮，点开底部抽屉多选（树形缩进，值用字符串，避免「未分类」id=0 被当成空）
const filters = ref({ cat: '' });
const groups = [];
const flatCats = (nodes, depth = 0) => (nodes || []).flatMap((n) => [{ value: String(n.id), label: n.label, depth }, ...flatCats(n.children, depth + 1)]);
const pickers = computed(() => (wide.value ? [] : [{ key: 'cat', label: '分类', title: '选择商品分类（可多选）', options: flatCats(categories.value) }]));
const picked = computed({
  get: () => ({ cat: checkedNodes.value.map((n) => String(n.id)) }),
  set: (v) => {
    checkedNodes.value = (v.cat || []).map((id) => findCategory(categories.value, id)).filter(Boolean);
    currentNode.value = treeData.value[0];
  },
});
watch(wide, async (w) => {
  if (w) {
    warehouse.value = '';
    stockOrder.value = '';
    includeStopped.value = false;
  }
  if (w && filters.value.cat) filters.value = { cat: '' };
  page.value = 1;
  load();
  if (w) {
    await nextTick();
    treeRef.value && treeRef.value.setCheckedKeys(checkedNodes.value.map((n) => n.id));
  }
});

// 筛选记忆（按账号）：勾选的分类 + 点选的节点；进页自动恢复，没恢复完之前不写回，免得把旧记忆冲掉
const memoryReady = ref(false);
watch([checkedNodes, currentNode], () => {
  if (!memoryReady.value) return;
  saveFilter(auth.user, MEMORY_KEY, {
    checked: checkedNodes.value.map((n) => n.id),
    current: currentNode.value.id === 'all' ? null : currentNode.value.id,
  });
});

async function restoreFilter(saved) {
  const checked = (saved.checked || []).map((id) => findCategory(categories.value, id)).filter(Boolean);
  const cur = findCategory(categories.value, saved.current);
  if (checked.length) {
    checkedNodes.value = checked;
    currentNode.value = treeData.value[0];
    await nextTick();
    treeRef.value && treeRef.value.setCheckedKeys(checked.map((n) => n.id));
  } else if (cur) {
    if (wide.value) {
      currentNode.value = cur;
      await nextTick();
      treeRef.value && treeRef.value.setCurrentKey(cur.id);
    } else {
      checkedNodes.value = [cur];
    }
  }
}

// 侧栏「+」/ 首页卡片：带 ?add=1 进来，直接弹新增商品（不先停在列表上）
function consumeQuickAdd() {
  if (route.path !== '/goods' || route.query.add !== '1') return;
  router.replace({ path: '/goods' });
  nextTick(() => {
    if (addState.value.disabled) return notifyError(new Error(addState.value.tip));
    formRef.value && formRef.value.open();
  });
}
watch(() => route.query.add, consumeQuickAdd);
onActivated(consumeQuickAdd);

function onScan(code) {
  keyword.value = code;
  onSearch();
}

// 首页搜索 / 扫码「搜商品」：带 ?q= 进来，填入搜索框后清掉参数
function consumeQuery() {
  const q = route.query.q;
  if (route.path !== '/goods' || typeof q !== 'string' || !q) return;
  router.replace({ path: '/goods' });
  onScan(q);
}
watch(() => route.query.q, consumeQuery);
onActivated(consumeQuery);

function pickCategory(id) {
  const hit = id ? findCategory(categories.value, id) : null;
  checkedNodes.value = hit ? [hit] : [];
  currentNode.value = treeData.value[0];
  page.value = 1;
  load();
}
function onSortStock(o) {
  stockOrder.value = o;
  page.value = 1;
  load();
}
function onWarehouse(w) {
  warehouse.value = w;
}
async function loadWarehouses() {
  try {
    warehouses.value = (await fetchWarehouses()).map((w) => w.name).filter(Boolean);
  } catch (_) {
    warehouses.value = [];
  }
}

const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });

onMounted(async () => {
  if (!wide.value) loadWarehouses();
  const saved = loadFilter(auth.user, MEMORY_KEY);
  const hasSaved = !!saved && ((saved.checked || []).length > 0 || (saved.current != null && saved.current !== ''));
  if (!hasSaved) load();
  try {
    categories.value = await fetchCategoryTree();
    if (hasSaved) {
      await restoreFilter(saved);
      load();
    }
    memoryReady.value = true;
  } catch (e) {
    notifyError(e);
    if (hasSaved) load();
  }
});
</script>

<template>
  <div class="pl">
    <ProductMobile
      v-if="!wide"
      v-model:keyword="keyword"
      :warehouse="warehouse"
      :include-stopped="includeStopped"
      :stock-order="stockOrder"
      :rows="rows"
      :total="total"
      :loading="loading"
      :load-error="loadError"
      :category-options="pickers.length ? pickers[0].options : []"
      :category-picked="picked.cat || []"
      :warehouses="warehouses"
      :stock-sum="stockSum"
      :stock-value="stockValue"
      :can-view-cost="auth.canViewCost"
      :add-state="addState"
      :state-of="stateOf"
      @update:warehouse="onWarehouse"
      @update:stockOrder="onSortStock"
      @update:includeStopped="(v) => (includeStopped = v)"
      @pick-category="pickCategory"
      @search="onSearch"
      @add="formRef.open()"
      @detail="(row) => detailRef.open(row.id)"
      @edit="(row) => formRef.open(row.id)"
      @delete="onDelete"
      @more="onMore"
      @scan="onScan"
      @export="onExportPicked"
      @retry="reload"
      @to-combo="router.push('/goods/combo')"
    />
    <aside v-if="wide" class="pl-tree">
      <div class="pl-tree-head">商品分类</div>
      <el-tree
        ref="treeRef"
        :data="treeData"
        node-key="id"
        :default-expanded-keys="['all']"
        :expand-on-click-node="false"
        show-checkbox
        check-strictly
        :props="{ label: 'label', children: 'children', disabled: (d) => d.id === 'all' }"
        highlight-current
        :current-node-key="'all'"
        @node-click="onNodeClick"
        @check="onNodeCheck"
      />
      <div class="pl-tree-foot">分类为同步档案，本页只读；可勾选多个分类</div>
    </aside>

    <section v-if="wide" class="pl-main">
      <ListFilterBar
        v-model:keyword="keyword"
        v-model:filters="filters"
        v-model:picked="picked"
        placeholder="搜索 编号 / 名称 / 条码 / 助记码"
        :groups="groups"
        :pickers="pickers"
        :tags="tags"
        add-text="新增商品"
        :add-disabled="addState.disabled"
        :add-tip="addState.disabled ? addState.tip : ''"
        :exporting="exporting"
        @search="onSearch"
        @clear-tag="clearTags"
        @clear-tags="clearTags"
        @add="formRef.open()"
        @export="onExport"
        @scan="onScan"
      />

      <div class="pl-table">
        <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
        <AppList
          table-key="products"
          :columns="columns"
          :data="listRows"
          :loading="loading"
          row-key="id"
          selection
          status-field="sourceLabel"
          :status-tone="sourceTone"
          empty-text="暂无商品"
          @row-click="(row) => detailRef.open(row.id)"
        >
          <template #batch="{ rows: picked }">
            <el-button class="zz-op" plain type="primary" @click="onExportPicked(picked)">导出所选</el-button>
          </template>
          <template #col-name="{ row }">
            <span class="pl-name" :title="row.name">{{ row.name }}</span>
          </template>
          <template #col-costPrice="{ row }">{{ auth.canViewCost ? fmtMoney(row.costPrice) : '—' }}</template>
          <template #col-salePrice="{ row }">{{ fmtMoney(row.salePrice) }}</template>
          <template #col-stock="{ row }">{{ qty(row.stock) }}</template>
          <template #col-ops="{ row }">
            <el-button class="zz-op" plain type="primary" @click.stop="detailRef.open(row.id)">详情</el-button>
            <el-tooltip :content="stateOf(row).reason" :disabled="stateOf(row).editable" placement="top">
              <span>
                <el-button class="zz-op" plain type="primary" :disabled="!stateOf(row).editable" @click.stop="formRef.open(row.id)">编辑</el-button>
              </span>
            </el-tooltip>
            <el-tooltip :content="stateOf(row).reason" :disabled="stateOf(row).editable" placement="top">
              <span>
                <el-button class="zz-op" plain type="danger" :disabled="!stateOf(row).editable" @click.stop="onDelete(row)">删除</el-button>
              </span>
            </el-tooltip>
          </template>
        </AppList>
      </div>

      <div class="pl-pager">
        <span v-if="wide" class="pl-total">共 {{ total }} 条</span>
        <LoadMore v-if="!wide" :shown="rows.length" :total="total" :loading="loading" @more="onMore" />
        <el-pagination
          v-else
          background
          :pager-count="7"
          layout="prev, pager, next, jumper"
          :page-size="PAGE_SIZE"
          :total="total"
          :current-page="page"
          @current-change="onPage"
        />
      </div>
    </section>

    <ProductFormDialog ref="formRef" :categories="categories" @saved="reload" />
    <ProductDetailDialog ref="detailRef" @edit="(id) => formRef.open(id)" />
  </div>
</template>

<style scoped>
.pl-table { display: flex; flex-direction: column; }
.pl-table > .bt { flex: 1; }
.pl-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; vertical-align: middle; display: inline-block; max-width: calc(100% - 56px); }
</style>
