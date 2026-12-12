<script setup>
import { computed, nextTick, onActivated, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import { categoryKind, deleteWarning, filterCategories } from '@/api/adapters/partnerCategory';
import { deleteCategory, fetchCategories, moveCategory } from '@/api/partnerCategories';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import CategoryDialog from './category/CategoryDialog.vue';

const props = defineProps({ kind: { type: String, default: 'customer' } });
const K = categoryKind(props.kind);
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();

const canWrite = computed(() => auth.can(K.writePerm));
const keyword = ref('');
const all = ref([]);
const loading = ref(false);
const loadError = ref('');

const barGroups = [];
const bar = ref({});

let seq = 0;
async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchCategories(K.kind);
    if (my === seq) all.value = r;
  } catch (e) {
    if (my !== seq) return;
    all.value = [];
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}

const filtered = computed(() => filterCategories(all.value, keyword.value));

const columns = computed(() => [
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  {
    prop: 'name',
    label: '分类名称',
    minWidth: 260,
    locked: 'left',
    card: 'title',
  },
  { prop: 'source', label: '来源', width: 100, card: 'sub' },
  {
    prop: 'ops',
    label: '操作',
    width: 330,
    locked: 'right',
    className: 'col-ops',
    noTooltip: true
  }
]);

function onSearch() {}

function openNew(parentId) {
  if (!canWrite.value) return notifyError(new Error('无分类维护权限'));
  formRef.value.open(null, parentId);
}

const openEdit = (row) => formRef.value.open(row);

function onMove(row, direction) {
  if (!canWrite.value) return;
  moveCategory(row.id, direction, K.kind)
    .then(() => load())
    .catch(e => notifyError(e));
}

async function onDelete(row) {
  if (!canWrite.value || row.system) return;
  const ok = await confirmAction({
    title: '删除分类',
    message: deleteWarning(all.value, row, K.kind),
    danger: true
  });
  if (!ok) return;
  try {
    await deleteCategory(row.id, K.kind);
    notifySuccess('已删除');
    load();
  } catch (e) {
    notifyError(e);
  }
}

function consumeQuickAdd() {
  if (route.path !== K.listPath || route.query.add !== '1') return;
  router.replace({ path: K.listPath });
  nextTick(() => openNew());
}

const formRef = ref(null);

onActivated(() => {
  load();
  consumeQuickAdd();
});

useHotkeys({
  F1: () => (canWrite.value ? openNew() : false),
  F5: () => load(),
});
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="keyword"
      v-model:filters="bar"
      :placeholder="`搜索 ${K.title}名称`"
      :groups="barGroups"
      :show-export="false"
      :show-scan="false"
      :add-text="K.addText"
      :add-disabled="!canWrite"
      :add-tip="canWrite ? '' : '无分类维护权限'"
      @search="onSearch"
      @add="openNew()"
    />

    <div class="so-table">
      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <AppList
        :table-key="K.tableKey"
        :columns="columns"
        :data="filtered"
        :loading="loading"
        row-key="id"
        :empty-text="keyword ? `没有符合条件的${K.title}，请尝试其他关键词` : `暂无${K.title}，点右上角「${K.addText}」建档`"
        :table-click="false"
      >
        <template #col-seq="{ $index }">{{ $index + 1 }}</template>
        <template #col-name="{ row }">
          <div :style="{ 'padding-left': row.depth * 20 + 'px' }">
            <el-link type="primary" underline="never" @click.stop="openEdit(row)">{{ row.name }}</el-link>
            <el-tag v-if="row.system" size="small" type="info" class="zz-tag-system">系统</el-tag>
          </div>
        </template>
        <template #col-ops="{ row }">
          <el-button v-if="canWrite" class="zz-op" plain type="primary" @click.stop="openNew(row.id)">新增下级</el-button>
          <el-button class="zz-op" plain type="primary" @click.stop="openEdit(row)">{{ canWrite ? '编辑' : '详情' }}</el-button>
          <el-button v-if="canWrite" class="zz-op" plain @click.stop="onMove(row, 'up')">上移</el-button>
          <el-button v-if="canWrite" class="zz-op" plain @click.stop="onMove(row, 'down')">下移</el-button>
          <el-button v-if="canWrite && !row.system" class="zz-op" plain type="danger" @click.stop="onDelete(row)">删除</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">共 {{ all.length }} 个分类</span>
    </div>

    <CategoryDialog ref="formRef" :kind="K.kind" :rows="all" :can-write="canWrite" @saved="load" />
  </div>
</template>

<style scoped>
.so { display: flex; flex-direction: column; height: 100%; min-height: 0; margin: calc(-1 * var(--zz-page-pad-x)); background: #fff; }
.so-table { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.so-pager { flex-shrink: 0; position: sticky; bottom: 0; display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-12); padding: var(--zz-space-8) var(--zz-page-pad-x); border-top: 1px solid var(--zz-border); background: #fff; }
.so-total { font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.so-total .warn { color: var(--zz-warn-text); font-style: normal; }
.so-table :deep(.el-table__body td.el-table__cell) { font-variant-numeric: tabular-nums; }
:deep(.zz-tag-system) { margin-left: 6px; }
</style>
