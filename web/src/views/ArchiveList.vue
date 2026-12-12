<script setup>
import { computed, nextTick, onActivated, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { buildGroupTags } from '@/components/list/filterBar';
import StatusTag from '@/components/StatusTag.vue';
import { deleteArchive, fetchArchives } from '@/api/archives';
import { STATUS_FILTER_OPTIONS, archiveKind, filterArchives, summarizeArchives, visibleFields } from '@/api/adapters/archive';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { confirmAction } from '@/utils/confirmAction';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import ArchiveFormDialog from './archive/ArchiveFormDialog.vue';

const props = defineProps({ kind: { type: String, default: 'warehouse' } });
const K = archiveKind(props.kind);
const MEMORY_KEY = K.tableKey;
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const wide = useIsWide();

const canManage = ref(true);
const canWrite = computed(() => auth.can(K.writePerm) && canManage.value);
const hasStatus = K.fields.some((f) => f.prop === 'status');
// 成本类字段（价格等级的「成本」）没有「成本查看」权限就不显示、不导出
const fields = visibleFields(K.key, auth.canViewCost);

const keyword = ref('');
const all = ref([]);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const barGroups = hasStatus ? [{ key: 'status', label: '状态', options: STATUS_FILTER_OPTIONS }] : [];
const bar = ref({ status: '' });
{
  const saved = loadFilter(auth.user, MEMORY_KEY) || {};
  const ok = (g, v) => (barGroups.find((x) => x.key === g)?.options.some((o) => o.value === v) ? v : '');
  bar.value = { status: ok('status', saved.status) };
}
watch(bar, () => saveFilter(auth.user, MEMORY_KEY, { ...bar.value }), { deep: true });
const tags = computed(() => buildGroupTags(barGroups, bar.value));

const filtered = computed(() => filterArchives(all.value, K.key, { q: keyword.value, status: bar.value.status }));
const list = useClientPage(filtered, wide);
const totals = computed(() => summarizeArchives(filtered.value, K.key));
const totalLabels = (K.totals || []).map((prop) => ({ prop, label: K.fields.find((f) => f.prop === prop).label }));
const emptyText = computed(() =>
  keyword.value || tags.value.length ? `没有符合条件的${K.title}，可点「高级查询」→「重置」` : `暂无${K.title}，点右上角「新增${K.title}」建档`,
);

const columns = computed(() => {
  const cols = [
    { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  ];

  fields.forEach((field) => {
    if (field.list === false) return;
    const col = {
      prop: field.prop,
      label: field.label,
      width: field.width,
      align: field.align || 'left',
      card: field.card,
      sortable: 'custom',
    };
    if (field.prop === 'name') {
      col.locked = 'left';
      col.minWidth = field.width;
    }
    if (field.type === 'money') {
      col.formatter = (r) => fmtMoney(r[field.prop]);
      col.align = 'right';
    }
    if (field.type === 'select' && (field.options || []).some((o) => o.label !== o.value)) {
      col.formatter = (r) => ((field.options || []).find((o) => o.value === r[field.prop]) || { label: r[field.prop] }).label;
    }
    cols.push(col);
  });

  cols.push({
    prop: 'ops',
    label: '操作',
    width: 150,
    locked: 'right',
    className: 'col-ops',
    noTooltip: true,
  });

  return cols;
});

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchArchives(K.key);
    if (my !== seq) return;
    canManage.value = r.canManage;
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
  bar.value = { status: '' };
  onSearch();
}

const formRef = ref(null);
const openNew = () => {
  if (!canWrite.value) return notifyError(new Error('无档案维护权限'));
  formRef.value.open();
};
const openEdit = (row) => formRef.value.open(row);
const onDelete = async (row) => {
  if (!canWrite.value) return;
  const ok = await confirmAction({
    title: `删除${K.title}`,
    message: `确定删除「${row.name}」？已被单据引用时系统可能拒绝。`,
    danger: true,
  });
  if (!ok) return;
  try {
    await deleteArchive(row.id, K.key);
    notifySuccess('已删除');
    load();
  } catch (e) {
    notifyError(e);
  }
};

const csvFields = fields.filter((f) => f.list !== false);
const CSV_HEAD = csvFields.map((f) => f.label);
const csvRow = (r) => csvFields.map((f) => r[f.prop] ?? '');

function onExportPicked(picked) {
  downloadCsv(`${K.title}_所选${picked.length}条_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, picked.map(csvRow));
  notifySuccess(`已导出所选 ${picked.length} 条`);
}
function onExport() {
  if (!filtered.value.length) return notifyError(new Error(`当前没有可导出的${K.title}`));
  downloadCsv(`${K.title}_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, list.sorted.value.map(csvRow));
  notifySuccess(`已导出 ${filtered.value.length} 条`);
}

function consumeQuickAdd() {
  if (route.path !== K.listPath || route.query.add !== '1') return;
  router.replace({ path: K.listPath });
  nextTick(openNew);
}
watch(() => route.query.add, consumeQuickAdd);

onActivated(() => {
  load();
  consumeQuickAdd();
});

useHotkeys({
  F1: () => (canWrite.value ? openNew() : false),
  F5: () => load(),
});

const { rows, page, pageSize } = list;
</script>

<template>
  <div class="so">
    <ListFilterBar
      v-model:keyword="keyword"
      v-model:filters="bar"
      :placeholder="`搜索 编号 / 名称 / 助记码 / 联系人 / 电话`"
      :groups="barGroups"
      :show-add="!K.readonly && !K.noAdd"
      :add-text="K.addText"
      :add-disabled="!canWrite"
      :add-tip="canWrite ? '' : '无档案维护权限'"
      :show-scan="false"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
      @add="openNew"
      @export="onExport"
    />

    <p v-if="K.hint" class="ar-hint">{{ K.hint }}</p>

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
        :status-field="hasStatus ? 'status' : undefined"
        :status-tone="hasStatus ? (r) => (r.disabled ? 'muted' : 'success') : undefined"
        @row-click="openEdit"
        @sort-change="list.onSort"
      >
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-name="{ row }">
          <div :style="{ 'padding-left': row.depth * 16 + 'px' }">
            <el-link type="primary" underline="never" @click.stop="openEdit(row)">{{ row.name }}</el-link>
          </div>
        </template>
        <template #col-status="{ row }">
          <StatusTag :label="row.status" :tone="row.disabled ? 'muted' : 'success'" />
        </template>
        <template #batch="{ rows: picked }">
          <el-button class="zz-op" plain type="primary" @click="onExportPicked(picked)">导出所选</el-button>
        </template>
        <template #col-ops="{ row }">
          <el-button class="zz-op" plain type="primary" @click.stop="openEdit(row)">{{ canWrite && !row.locked ? '编辑' : '详情' }}</el-button>
          <el-button v-if="canWrite && !K.noDelete && !row.locked" class="zz-op" plain type="danger" @click.stop="onDelete(row)">删除</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span v-if="loadError" class="so-total"><em class="warn">加载失败，列表为空</em>　<el-link type="primary" underline="never" @click="load">重试</el-link></span>
      <span v-else-if="loading && !all.length" class="so-total">加载中…</span>
      <span v-else class="so-total">
        合计（当前筛选 {{ totals.count }} 条）
        <template v-for="t in totalLabels" :key="t.prop">　{{ t.label }} {{ fmtMoney(totals[t.prop]) }}</template>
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

    <ArchiveFormDialog ref="formRef" :kind="K.key" :rows="all" :can-write="canWrite" @saved="load" />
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
.ar-hint { margin: 0; padding: var(--zz-space-4) var(--zz-page-pad-x); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); background: var(--zz-page-bg); }
@media (max-width: 1023.98px) {
  .ar-hint { display: none; }
}
</style>
