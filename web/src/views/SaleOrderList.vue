<script>
export default { name: 'SalesOrders' };
</script>

<script setup>
import { computed, onActivated, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Plus, Search } from '@element-plus/icons-vue';
import StatusTag from '@/components/StatusTag.vue';
import { confirmOrder, deleteOrder, fetchOrders, recallOrder } from '@/api/saleOrders';
import { LIST_LIMIT, PHASE_TONE, STATUS_OPTIONS, WRITE_PERM, paginate, sortRows, summarize } from '@/api/adapters/saleOrder';
import { useAuthStore } from '@/stores/auth';
import { fmtMoney, getDateRange } from '@/utils';

const router = useRouter();
const auth = useAuthStore();
const canWrite = computed(() => auth.can(WRITE_PERM));

const filters = reactive({ range: [], partner: '', status: '', q: '' });
const sort = reactive({ prop: '', order: '' });
const page = ref(1);
const pageSize = ref(50);
const all = ref([]);
const truncated = ref(false);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const sorted = computed(() => sortRows(all.value, sort.prop, sort.order));
const rows = computed(() => paginate(sorted.value, page.value, pageSize.value));
const totals = computed(() => summarize(all.value));
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });

const shortcuts = [
  { text: '今天', value: () => rangeOf('today') },
  { text: '本周', value: () => rangeOf('this_week') },
  { text: '本月', value: () => rangeOf('this_month') },
  { text: '本年', value: () => rangeOf('this_year') },
];
function rangeOf(name) {
  const r = getDateRange(name, new Date());
  return [new Date(`${r.from}T00:00:00`), new Date(`${r.to}T00:00:00`)];
}
const rangeModel = computed({
  get: () => (filters.range && filters.range.length ? filters.range : null),
  set: (v) => {
    filters.range = v ? [v[0], v[1]] : [];
  },
});

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchOrders({ ...filters, limit: LIST_LIMIT });
    if (my !== seq) return;
    all.value = r.rows;
    truncated.value = r.truncated;
    const pages = Math.max(1, Math.ceil(r.rows.length / pageSize.value));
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
  page.value = 1;
  load();
}
function onSort({ prop, order }) {
  sort.prop = prop || '';
  sort.order = order === 'ascending' ? 'asc' : order === 'descending' ? 'desc' : '';
  page.value = 1;
}
function onSize(n) {
  pageSize.value = n;
  page.value = 1;
}

const openOrder = (id) => router.push(`/sales/orders/${id}`);
const openNew = () => router.push('/sales/orders/new');
function onRowClick(row, column, event) {
  if (column.type === 'selection' || (event && event.target.closest('.col-ops'))) return;
  openOrder(row.id);
}

async function onConfirm(row) {
  try {
    await ElMessageBox.confirm(`确认审核订单「${row.docNo}」？审核后不能直接修改，需先弃审。`, '审核订单', {
      type: 'warning',
      confirmButtonText: '审核',
      cancelButtonText: '取消',
    });
  } catch (_) {
    return;
  }
  try {
    await confirmOrder(row.id, (tip) =>
      ElMessageBox.confirm(tip, '审核确认', { type: 'warning', confirmButtonText: '继续审核', cancelButtonText: '取消' })
        .then(() => true)
        .catch(() => false),
    );
    ElMessage.success('已审核');
  } catch (e) {
    if (!e.cancelled) ElMessage.error(e.message);
  }
  load();
}

async function onRecall(row) {
  try {
    await ElMessageBox.confirm(`确认弃审订单「${row.docNo}」？订单将回到草稿，已转出销售单的订单不能弃审。`, '弃审订单', {
      type: 'warning',
      confirmButtonText: '弃审',
      cancelButtonText: '取消',
    });
  } catch (_) {
    return;
  }
  try {
    await recallOrder(row.id);
    ElMessage.success('已弃审，订单回到草稿');
  } catch (e) {
    ElMessage.error(e.message);
  }
  load();
}

async function onDelete(row) {
  try {
    await ElMessageBox.confirm(`确定删除订单「${row.docNo}」？删除后不可恢复，已转出销售单的订单系统会拒绝。`, '删除订单', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    });
  } catch (_) {
    return;
  }
  try {
    await deleteOrder(row.id);
    ElMessage.success('已删除');
  } catch (e) {
    ElMessage.error(e.message);
  }
  load();
}

// 标签页 keep-alive：每次回到列表都刷新（别的标签里可能刚保存/审核过）
onActivated(load);
</script>

<template>
  <div class="so">
    <div class="so-toolbar">
      <el-date-picker
        v-model="rangeModel"
        type="daterange"
        range-separator="至"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        value-format="YYYY-MM-DD"
        :shortcuts="shortcuts"
        style="width: 260px"
        @change="onSearch"
      />
      <el-input
        v-model="filters.partner"
        clearable
        placeholder="客户"
        style="width: 160px"
        @keyup.enter="onSearch"
        @clear="onSearch"
      />
      <el-select v-model="filters.status" style="width: 120px" @change="onSearch">
        <el-option v-for="o in STATUS_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
      </el-select>
      <el-input
        v-model="filters.q"
        clearable
        type="search"
        placeholder="单号 / 备注 / 商品"
        style="width: 220px"
        :prefix-icon="Search"
        @keyup.enter="onSearch"
        @clear="onSearch"
      />
      <el-button type="primary" @click="onSearch">查询</el-button>
      <span class="spacer" />
      <el-tooltip content="您的岗位无销售开单权限" :disabled="canWrite" placement="bottom">
        <span>
          <el-button type="danger" :icon="Plus" :disabled="!canWrite" @click="openNew">新增销售订单</el-button>
        </span>
      </el-tooltip>
    </div>

    <div class="so-table zz-table">
      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <el-table
        v-loading="loading"
        :data="rows"
        height="100%"
        row-key="id"
        :row-style="{ height: 'var(--row-h)', cursor: 'pointer' }"
        :header-row-style="{ height: 'var(--head-h)' }"
        empty-text="暂无销售订单"
        @row-click="onRowClick"
        @sort-change="onSort"
      >
        <el-table-column type="selection" width="48" fixed="left" />
        <el-table-column prop="docNo" label="单据编号" width="190" fixed="left" sortable="custom" show-overflow-tooltip>
          <template #default="{ row }">
            <el-link type="primary" underline="never" @click.stop="openOrder(row.id)">{{ row.docNo }}</el-link>
          </template>
        </el-table-column>
        <el-table-column label="序号" width="64" align="center">
          <template #default="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        </el-table-column>
        <el-table-column prop="docDate" label="业务日期" width="116" sortable="custom" />
        <el-table-column prop="remark" label="单据备注" min-width="160" sortable="custom" show-overflow-tooltip />
        <el-table-column prop="statusLabel" label="状态" width="100" align="center" sortable="custom">
          <template #default="{ row }"><StatusTag :label="row.statusLabel" :tone="PHASE_TONE[row.phase]" /></template>
        </el-table-column>
        <el-table-column prop="partner" label="客户名称" min-width="220" sortable="custom" show-overflow-tooltip />
        <el-table-column prop="totalAmt" label="订货金额" width="130" align="right" sortable="custom">
          <template #default="{ row }">{{ fmtMoney(row.totalAmt) }}</template>
        </el-table-column>
        <el-table-column prop="warehouse" label="出库仓库" width="120" sortable="custom" show-overflow-tooltip />
        <el-table-column prop="salesperson" label="业务员" width="110" sortable="custom" show-overflow-tooltip />
        <el-table-column prop="totalQty" label="订货数量" width="110" align="right" sortable="custom">
          <template #default="{ row }">{{ qty(row.totalQty) }}</template>
        </el-table-column>
        <el-table-column prop="paidAmt" label="收款金额" width="130" align="right" sortable="custom">
          <template #default="{ row }">{{ fmtMoney(row.paidAmt) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" class-name="col-ops">
          <template #default="{ row }">
            <template v-if="row.phase === 'draft'">
              <el-button link type="primary" @click="openOrder(row.id)">编辑</el-button>
              <el-button link type="primary" :disabled="!canWrite" @click="onConfirm(row)">审核</el-button>
              <el-button link type="danger" :disabled="!canWrite" @click="onDelete(row)">删除</el-button>
            </template>
            <template v-else>
              <el-button link type="primary" @click="openOrder(row.id)">详情</el-button>
              <el-button v-if="row.phase === 'posted'" link type="primary" :disabled="!canWrite" @click="onRecall(row)">
                弃审
              </el-button>
              <el-button
                v-if="row.phase === 'posted'"
                link
                type="danger"
                :disabled="!canWrite"
                @click="onDelete(row)"
              >
                删除
              </el-button>
            </template>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="so-pager">
      <span class="so-total">
        合计（当前筛选 {{ totals.count }} 张）　订货数量 {{ qty(totals.totalQty) }}　订货金额 {{ fmtMoney(totals.totalAmt) }}
        <template v-if="truncated">　<em class="warn">仅显示最近 {{ LIST_LIMIT }} 张，请缩小日期范围</em></template>
      </span>
      <el-pagination
        background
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
.so-toolbar { display: flex; align-items: center; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-page-pad-x); border-bottom: 1px solid var(--zz-border); }
.so-toolbar .spacer { flex: 1; }
.so-table { flex: 1; min-height: 0; }
.so-pager { flex-shrink: 0; position: sticky; bottom: 0; display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-12); padding: var(--zz-space-8) var(--zz-page-pad-x); border-top: 1px solid var(--zz-border); background: #fff; }
.so-total { font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.so-total .warn { color: var(--zz-warn-text); font-style: normal; }
.so-table :deep(.el-table__body td.el-table__cell) { font-variant-numeric: tabular-nums; }
</style>
