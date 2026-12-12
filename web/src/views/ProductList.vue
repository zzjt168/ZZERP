<script>
export default { name: 'Goods' };
</script>

<script setup>
import { computed, onMounted, ref } from 'vue';
import { Plus, Search, Upload, Download } from '@element-plus/icons-vue';
import { fetchCategoryTree, fetchProducts, fetchAllProducts, deleteProduct } from '@/api/products';
import { editState } from '@/api/adapters/product';
import { useAuthStore } from '@/stores/auth';
import AppList from '@/components/list/AppList.vue';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import ProductFormDialog from './product/ProductFormDialog.vue';
import ProductDetailDialog from './product/ProductDetailDialog.vue';

const PAGE_SIZE = 20;
const auth = useAuthStore();
const wide = useIsWide();

const treeRef = ref(null);
const categories = ref([]);
const treeData = computed(() => [{ id: 'all', label: '全部商品', children: categories.value }]);
const currentNode = ref({ id: 'all', label: '全部商品' });

const keyword = ref('');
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
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchProducts({ q: keyword.value, node: currentNode.value, page: page.value, pageSize: PAGE_SIZE });
    if (my !== seq) return;
    rows.value = r.rows;
    total.value = r.total;
  } catch (e) {
    if (my !== seq) return;
    rows.value = [];
    total.value = 0;
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}

function onNodeClick(node) {
  currentNode.value = node;
  page.value = 1;
  load();
}

function onSearch() {
  page.value = 1;
  load();
}

function onPage(p) {
  page.value = p;
  load();
}

const formRef = ref(null);
const detailRef = ref(null);

async function onDelete(row) {
  if (!(await confirmAction({ title: '删除商品', message: `确定删除商品「${row.name}」？有库存或已被单据引用时系统会拒绝。`, danger: true }))) return;
  try {
    await deleteProduct(row.id);
    notifySuccess('已删除');
    load();
  } catch (e) {
    notifyError(e);
  }
}

const csvCell = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
const exporting = ref(false);

async function onExport() {
  exporting.value = true;
  try {
    const all = await fetchAllProducts({ q: keyword.value, node: currentNode.value });
    const showCost = auth.canViewCost;
    const head = ['商品编号', '名称', '分类', '单位', ...(showCost ? ['采购价'] : []), '销售价', '库存'];
    const lines = [head.map(csvCell).join(',')];
    for (const p of all) {
      lines.push(
        [p.code, p.name, p.category, p.unit, ...(showCost ? [p.costPrice] : []), p.salePrice, p.stock]
          .map(csvCell)
          .join(','),
      );
    }
    const blob = new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `商品资料_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
    notifySuccess(`已导出 ${all.length} 条`);
  } catch (e) {
    notifyError(e);
  } finally {
    exporting.value = false;
  }
}

// 表格列：编号左锁、操作右锁；本页内排序（后端商品列表无排序参数，排序只作用于当前页）
const columns = computed(() => [
  { prop: 'code', label: '商品编号', width: 180, locked: 'left', sortable: true },
  { prop: 'name', label: '名称', minWidth: 260, sortable: true, noTooltip: true, card: 'title' },
  { prop: 'category', label: '分类', width: 140, sortable: true },
  { prop: 'unit', label: '单位', width: 90, sortable: true },
  { prop: 'costPrice', label: '采购价', width: 110, align: 'right', sortable: auth.canViewCost },
  { prop: 'salePrice', label: '销售价', width: 110, align: 'right', sortable: true, card: 'sub', formatter: (r) => fmtMoney(r.salePrice) },
  { prop: 'stock', label: '库存', width: 110, align: 'right', sortable: true, card: 'sub', formatter: (r) => qty(r.stock) },
  { prop: 'ops', label: '操作', width: 170, locked: 'right', noTooltip: true },
]);

// F1 新增商品 / F5 只刷新本标签数据
useHotkeys({
  F1: () => (addState.value.disabled ? false : formRef.value.open()),
  F5: () => load(),
});

const listRows = computed(() =>
  rows.value.map((r) => ({ ...r, sourceLabel: r.source === 'gjp' ? '管家婆' : '泽众自有' })),
);
const sourceTone = (row) => (row.source === 'gjp' ? 'info' : 'success');

const nodeId = computed({
  get: () => currentNode.value.id,
  set: (id) => {
    const hit = findNode(treeData.value, id);
    if (hit) onNodeClick(hit);
  },
});
function findNode(list, id) {
  for (const n of list) {
    if (n.id === id) return n;
    const sub = n.children && findNode(n.children, id);
    if (sub) return sub;
  }
  return null;
}

const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });

onMounted(async () => {
  load();
  try {
    categories.value = await fetchCategoryTree();
  } catch (e) {
    notifyError(e);
  }
});
</script>

<template>
  <div class="pl">
    <aside v-if="wide" class="pl-tree">
      <div class="pl-tree-head">商品分类</div>
      <el-tree
        ref="treeRef"
        :data="treeData"
        node-key="id"
        :props="{ label: 'label', children: 'children' }"
        :default-expanded-keys="['all']"
        :expand-on-click-node="false"
        highlight-current
        :current-node-key="'all'"
        @node-click="onNodeClick"
      />
      <div class="pl-tree-foot">分类由管家婆同步，本页只读</div>
    </aside>

    <section class="pl-main">
      <div class="pl-toolbar">
        <el-tree-select
          v-if="!wide"
          v-model="nodeId"
          class="pl-cat"
          :data="treeData"
          node-key="id"
          :props="{ label: 'label', children: 'children' }"
          :render-after-expand="false"
          check-on-click-node
          default-expand-all
        />
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索商品名称 / 编号"
          style="width: 260px"
          :prefix-icon="Search"
          @keyup.enter="onSearch"
          @clear="onSearch"
        />
        <el-button type="primary" @click="onSearch">查询</el-button>
        <span class="spacer" />
        <el-tooltip :content="addState.tip" placement="bottom">
          <span>
            <el-button type="danger" :icon="Plus" :disabled="addState.disabled" @click="formRef.open()">新增</el-button>
          </span>
        </el-tooltip>
        <el-tooltip content="后端暂无商品导入接口" placement="bottom">
          <span><el-button :icon="Upload" disabled>导入</el-button></span>
        </el-tooltip>
        <el-button :icon="Download" :loading="exporting" @click="onExport">导出</el-button>
      </div>

      <div class="pl-table">
        <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
        <AppList
          table-key="products"
          :columns="columns"
          :data="listRows"
          :loading="loading"
          row-key="id"
          status-field="sourceLabel"
          :status-tone="sourceTone"
          empty-text="暂无商品"
          :table-click="false"
          @row-click="(row) => detailRef.open(row.id)"
          @row-dblclick="(row) => detailRef.open(row.id)"
        >
          <template #col-name="{ row }">
            <span class="pl-name" :title="row.name">{{ row.name }}</span>
            <el-tag v-if="row.source === 'gjp'" size="small" type="info" class="src-tag">管家婆</el-tag>
          </template>
          <template #col-costPrice="{ row }">{{ auth.canViewCost ? fmtMoney(row.costPrice) : '—' }}</template>
          <template #col-salePrice="{ row }">{{ fmtMoney(row.salePrice) }}</template>
          <template #col-stock="{ row }">{{ qty(row.stock) }}</template>
          <template #col-ops="{ row }">
            <el-button link type="primary" @click="detailRef.open(row.id)">详情</el-button>
            <el-tooltip :content="stateOf(row).reason" :disabled="stateOf(row).editable" placement="top">
              <span>
                <el-button link type="primary" :disabled="!stateOf(row).editable" @click="formRef.open(row.id)">编辑</el-button>
              </span>
            </el-tooltip>
            <el-tooltip :content="stateOf(row).reason" :disabled="stateOf(row).editable" placement="top">
              <span>
                <el-button link type="danger" :disabled="!stateOf(row).editable" @click="onDelete(row)">删除</el-button>
              </span>
            </el-tooltip>
          </template>
        </AppList>
      </div>

      <div class="pl-pager">
        <span class="pl-total">共 {{ total }} 条</span>
        <el-pagination
          background
          :pager-count="wide ? 7 : 5"
          :layout="wide ? 'prev, pager, next, jumper' : 'prev, pager, next'"
          :page-size="PAGE_SIZE"
          :total="total"
          :current-page="page"
          @current-change="onPage"
        />
      </div>
    </section>

    <ProductFormDialog ref="formRef" :categories="categories" @saved="load" />
    <ProductDetailDialog ref="detailRef" @edit="(id) => formRef.open(id)" />
  </div>
</template>

<style scoped>
.pl-table { display: flex; flex-direction: column; }
.pl-table > .bt { flex: 1; }
.pl-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; vertical-align: middle; display: inline-block; max-width: calc(100% - 56px); }
</style>
