<script>
export default { name: 'Operators' };
</script>

<script setup>
// 操作员 / 分权：操作员列表（搜索 / 角色 / 状态筛选）+ 新增 / 编辑弹窗（含账号级权限开关）+ 岗位权限矩阵弹窗。
// 后端 /api/erp/operators 一次返回全量（无分页），搜索 / 筛选 / 排序 / 翻页都在前端；形态同商品页：
// ≥1024 表格 + 分页，<1024 默认触控表格 + 一行筛选条 + 高级查询抽屉。仅有 erp.operators 的老板岗可改。
import { computed, nextTick, onActivated, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { buildGroupTags } from '@/components/list/filterBar';
import { fetchOperatorBoard } from '@/api/operators';
import { OPERATOR_PERM, STATUS_OPTIONS, filterOperators, summarizeOperators } from '@/api/adapters/operator';
import { matchKeyword } from '@/utils/tableSort';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { notifyError } from '@/utils/notify';
import OperatorFormDialog from './operator/OperatorFormDialog.vue';
import PostPermDialog from './operator/PostPermDialog.vue';

const MEMORY_KEY = 'operators';
const LIST_PATH = '/operators';
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const wide = useIsWide();

const canManage = computed(() => auth.can(OPERATOR_PERM));
const keyword = ref('');
const all = ref([]);
const roleOptions = ref([]);
const banner = ref('');
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const barGroups = computed(() => [
  { key: 'role', label: '角色', options: roleOptions.value },
  { key: 'status', label: '状态', options: STATUS_OPTIONS },
]);
const bar = ref({ role: '', status: '' });
{
  const saved = loadFilter(auth.user, MEMORY_KEY) || {};
  bar.value = { role: typeof saved.role === 'string' ? saved.role : '', status: STATUS_OPTIONS.some((o) => o.value === saved.status) ? saved.status : '' };
}
watch(bar, () => saveFilter(auth.user, MEMORY_KEY, { ...bar.value }), { deep: true });
const tags = computed(() => buildGroupTags(barGroups.value, bar.value));

const filtered = computed(() =>
  filterOperators(all.value, bar.value).filter((r) => matchKeyword(r, keyword.value, ['account', 'name', 'roleLabel', 'mobile', 'warehouse', 'remark'])),
);
const list = useClientPage(filtered, wide);
const totals = computed(() => summarizeOperators(filtered.value));
const emptyText = computed(() =>
  keyword.value || tags.value.length ? '没有符合条件的操作员，可点「高级查询」→「重置」' : '暂无操作员，点右上角「新增操作员」建档',
);

const columns = [
  { prop: 'account', label: '登录账号', minWidth: 150, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'name', label: '姓名', width: 110, sortable: 'custom' },
  { prop: 'roleLabel', label: '所属角色', width: 130, sortable: 'custom', card: 'sub' },
  { prop: 'mobile', label: '手机', width: 130 },
  { prop: 'warehouse', label: '默认仓库', width: 110 },
  { prop: 'statusLabel', label: '状态', width: 80, align: 'center', sortable: 'custom', card: 'sub' },
  { prop: 'remark', label: '备注', minWidth: 160 },
  { prop: 'ops', label: '操作', width: 170, locked: 'right', className: 'col-ops', noTooltip: true },
];

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const b = await fetchOperatorBoard();
    if (my !== seq) return;
    all.value = b.rows;
    roleOptions.value = b.roleOptions;
    banner.value = b.banner;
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
  bar.value = { role: '', status: '' };
  onSearch();
}

const formRef = ref(null);
const postRef = ref(null);
const openNew = () => {
  if (!canManage.value) return notifyError(new Error('仅老板岗可管理操作员'));
  formRef.value.open(null, bar.value.role);
};
const openEdit = (row) => formRef.value.open(row);
const openPost = (code) => postRef.value.open(code);
const memberCountOf = (code) => all.value.filter((r) => r.roleCode === code).length;

// 侧栏「+」/ 首页卡片：带 ?add=1 进来，直接弹新增操作员
function consumeQuickAdd() {
  if (route.path !== LIST_PATH || route.query.add !== '1') return;
  router.replace({ path: LIST_PATH });
  nextTick(openNew);
}
watch(() => route.query.add, consumeQuickAdd);

onActivated(() => {
  load();
  consumeQuickAdd();
});

useHotkeys({
  F1: () => (canManage.value ? openNew() : false),
  F5: () => load(),
});

const { rows, page, pageSize } = list;
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="keyword"
      v-model:filters="bar"
      placeholder="搜索 账号 / 姓名 / 角色 / 手机 / 备注"
      :groups="barGroups"
      add-text="新增操作员"
      :add-disabled="!canManage"
      :add-tip="canManage ? '' : '仅老板岗可管理操作员'"
      :show-export="false"
      :show-scan="false"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
      @add="openNew"
    />

    <div v-if="roleOptions.length" class="op-posts" data-testid="op-posts">
      <span class="op-posts-hd">岗位分权</span>
      <el-button
        v-for="o in roleOptions"
        :key="o.value"
        class="zz-op"
        plain
        :type="bar.role === o.value ? 'primary' : 'default'"
        :data-post="o.value"
        @click="openPost(o.value)"
      >{{ o.label }}</el-button>
    </div>

    <div class="so-table">
      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <AppList
        :table-key="MEMORY_KEY"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="id"
        :empty-text="emptyText"
        @row-click="openEdit"
        @sort-change="list.onSort"
      >
        <template #col-account="{ row }">
          <el-link type="primary" underline="never" @click.stop="openEdit(row)">{{ row.account }}</el-link>
        </template>
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-statusLabel="{ row }">
          <span :class="{ 'op-off': !row.enabled }">{{ row.statusLabel }}</span>
        </template>
        <template #col-ops="{ row }">
          <el-button class="zz-op" plain type="primary" @click.stop="openEdit(row)">{{ canManage ? '编辑' : '详情' }}</el-button>
          <el-button class="zz-op" plain type="primary" :disabled="!row.roleCode" @click.stop="openPost(row.roleCode)">岗位权限</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">合计（当前筛选 {{ totals.count }} 人，启用 {{ totals.enabled }}）</span>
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

    <OperatorFormDialog ref="formRef" :role-options="roleOptions" :rows="all" :can-write="canManage" @saved="load" @edit-post="openPost" />
    <PostPermDialog ref="postRef" :member-count-of="memberCountOf" @saved="auth.loadMe().catch(() => {})" />
  </div>
</template>

<style scoped>
.so { display: flex; flex-direction: column; height: 100%; min-height: 0; margin: calc(-1 * var(--zz-page-pad-x)); background: #fff; }
.so-table { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.so-table > .bt { flex: 1; }
.so-pager { flex-shrink: 0; position: sticky; bottom: 0; display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-12); padding: var(--zz-space-8) var(--zz-page-pad-x); border-top: 1px solid var(--zz-border); background: #fff; }
.so-total { font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.so-total .warn { color: var(--zz-warn-text); font-style: normal; }
.op-posts { flex-shrink: 0; display: flex; align-items: center; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-page-pad-x); border-bottom: 1px solid var(--zz-border); overflow-x: auto; white-space: nowrap; }
.op-posts-hd { flex-shrink: 0; font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.op-posts .el-button { flex-shrink: 0; margin: 0; }
.op-off { color: var(--zz-danger); }
</style>
