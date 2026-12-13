<script setup>
// 结存：把当前各仓库存账面（数量 × 成本）存成一份快照，盘点前后对照用。生成前先看「当前账面」预览；
// 生成会覆盖「最近一次结存明细」（历史只留汇总，最多 30 条），所以要勾选风险提示。不改库存、不改成本。
defineOptions({ name: 'StockClosing' });
import { computed, onActivated, reactive, ref } from 'vue';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import DangerConfirm from '@/components/DangerConfirm.vue';
import { createClosing, fetchClosing } from '@/api/systemTools';
import { CLOSING_PAGE as P, CLOSING_VIEW_PERMS, CLOSING_WRITE_PERMS, filterClosingRows } from '@/api/adapters/systemTools';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';

const auth = useAuthStore();
const wide = useIsWide();
const canView = computed(() => CLOSING_VIEW_PERMS.some((p) => auth.can(p)));
const canWrite = computed(() => CLOSING_WRITE_PERMS.some((p) => auth.can(p)));

const keyword = ref('');
const data = ref(null);
const loading = ref(false);
const loadError = ref('');
const justMade = ref(null);
let seq = 0;

const all = computed(() => (data.value ? data.value.latest.rows : []));
const shown = computed(() => filterClosingRows(all.value, keyword.value));
const list = useClientPage(shown, wide);
const { rows, page, pageSize } = list;
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });

const columns = [
  { prop: 'sku', label: '货号', width: 150, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'name', label: '品名', minWidth: 200, sortable: 'custom', card: 'sub' },
  { prop: 'warehouse', label: '仓库', width: 120, sortable: 'custom' },
  { prop: 'qty', label: '数量', width: 110, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => qty(r.qty) },
  { prop: 'cost', label: '成本', width: 110, align: 'right', sortable: 'custom', formatter: (r) => qty(r.cost) },
  { prop: 'amt', label: '存货金额', width: 130, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => fmtMoney(r.amt) },
];

async function load() {
  if (!canView.value) return;
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const d = await fetchClosing();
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
const onSearch = () => list.reset();

const dlg = reactive({ open: false, busy: false });
const lines = computed(() => [
  `将保存当前账面快照：${data.value ? data.value.preview.lines : 0} 行，存货金额 ${fmtMoney(data.value ? data.value.preview.amt : 0)}。`,
  data.value && data.value.latest.at ? `会覆盖「最近一次结存明细」（${data.value.latest.at}，${data.value.latest.lines} 行）；历史汇总仍保留。` : '这是第一次结存，没有旧明细会被覆盖。',
  '只保存快照，不会改动库存数量与成本。',
]);
const acks = computed(() => [{ key: 'seen', label: data.value && data.value.latest.at ? '我知道会覆盖最近一次结存明细' : '我确认要生成结存快照' }]);

async function onConfirm() {
  dlg.busy = true;
  try {
    justMade.value = await createClosing();
    dlg.open = false;
    notifySuccess('结存已保存');
    await load();
  } catch (e) {
    notifyError(e);
  } finally {
    dlg.busy = false;
  }
}

function onExport() {
  if (!shown.value.length) return notifyError(new Error('当前没有可导出的结存明细'));
  const at = (data.value.latest.at || '').slice(0, 10);
  downloadCsv(`结存明细_${at || new Date().toISOString().slice(0, 10)}.csv`, ['货号', '品名', '仓库', '数量', '成本', '存货金额'], list.sorted.value.map((r) => [r.sku, r.name, r.warehouse, r.qty, r.cost, r.amt]));
  notifySuccess(`已导出 ${shown.value.length} 行`);
}

onActivated(load);
useHotkeys({ F5: () => load() });
</script>

<template>
  <div class="so cl" data-closing>
    <div class="cl-head">
      <p class="cl-hint">对齐管家婆「数据处理」：保存当前各仓库存账面快照，便于盘点前后对照。只存快照，不改库存和成本。</p>
      <el-alert v-if="!canView" title="您的岗位没有查看结存的权限（需要库存查看 / 库存写权限）" type="warning" show-icon :closable="false" data-cl-deny />
      <el-alert v-else-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <div v-if="data" class="cl-cards">
        <div class="cl-card" data-cl-preview>
          <div class="cl-lab">当前账面（预览）</div>
          <div class="cl-val">{{ fmtMoney(data.preview.amt) }}</div>
          <div class="cl-sub">{{ data.preview.lines }} 行</div>
        </div>
        <div class="cl-card" data-cl-latest>
          <div class="cl-lab">最近一次结存</div>
          <div class="cl-val">{{ data.latest.at ? fmtMoney(data.latest.amt) : '—' }}</div>
          <div class="cl-sub">{{ data.latest.at ? `${data.latest.at} · ${data.latest.lines} 行` : '还没有结存' }}</div>
        </div>
      </div>
      <div class="cl-ops">
        <el-button class="cl-btn" :loading="loading" :disabled="!canView" data-cl-refresh @click="load">刷新</el-button>
        <el-tooltip :disabled="canWrite" content="您的岗位没有生成结存的权限" placement="top">
          <span class="cl-run-wrap">
            <el-button class="cl-btn" type="danger" :disabled="!canWrite || !data" data-cl-run @click="dlg.open = true">生成结存快照…</el-button>
          </span>
        </el-tooltip>
      </div>
      <el-alert v-if="justMade" type="success" show-icon :closable="false" data-cl-result :title="`已保存：${justMade.at} · ${justMade.lines} 行 · 金额 ${fmtMoney(justMade.amt)}`" />
      <details v-if="data && data.history.length" class="cl-hist" data-cl-history>
        <summary>历史结存（{{ data.history.length }} 次，只留汇总）</summary>
        <ul>
          <li v-for="h in data.history" :key="h.key"><span>{{ h.at }}</span><span>{{ h.lines }} 行</span><span class="amt">{{ fmtMoney(h.amt) }}</span></li>
        </ul>
      </details>
    </div>

    <ListFilterBar
      v-model:keyword="keyword"
      placeholder="搜索 货号 / 品名 / 仓库（最近一次结存明细）"
      :show-add="false"
      :show-scan="false"
      @search="onSearch"
      @export="onExport"
    />

    <div class="so-table">
      <AppList
        :table-key="P.tableKey"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="key"
        :table-click="false"
        :empty-text="canView ? (data && data.latest.at ? '没有符合筛选的明细' : '还没有结存快照，生成后在这里看明细') : '无权限'"
        @sort-change="list.onSort"
      >
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
      </AppList>
    </div>

    <div class="so-pager">
      <span class="so-total">共 {{ shown.length }} 行<template v-if="data && data.latest.truncated">　<em class="warn">仅显示前 {{ all.length }} 行，完整明细以快照为准</em></template></span>
      <LoadMore v-if="!wide" :shown="rows.length" :total="shown.length" :loading="loading" @more="list.onMore" />
      <el-pagination
        v-else
        background
        :pager-count="7"
        layout="total, sizes, prev, pager, next, jumper"
        :page-sizes="[20, 50, 100]"
        :page-size="pageSize"
        :total="shown.length"
        :current-page="page"
        @current-change="(p) => (page = p)"
        @size-change="list.onSize"
      />
    </div>

    <DangerConfirm
      v-model="dlg.open"
      title="生成结存快照"
      summary="请确认要保存一份新的结存快照。"
      :lines="lines"
      :acks="acks"
      :danger="false"
      confirm-text="生成快照"
      :busy="dlg.busy"
      @confirm="onConfirm"
    />
  </div>
</template>

<style scoped>
.so { display: flex; flex-direction: column; height: 100%; min-height: 0; margin: calc(-1 * var(--zz-page-pad-x)); background: #fff; }
.so-table { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.so-table > .bt { flex: 1; }
.so-pager { flex-shrink: 0; position: sticky; bottom: 0; display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-12); padding: var(--zz-space-8) var(--zz-page-pad-x); border-top: 1px solid var(--zz-border); background: #fff; }
.so-total { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.so-total .warn { color: var(--zz-warn-text); font-style: normal; }
.cl-head { flex-shrink: 0; display: flex; flex-direction: column; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-page-pad-x); border-bottom: 1px solid var(--zz-border); }
.cl-hint { margin: 0; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); line-height: 1.6; }
.cl-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: var(--zz-space-8); }
.cl-card { padding: var(--zz-space-8) var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; }
.cl-lab { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.cl-val { font-size: var(--zz-fs-16); font-weight: 600; font-variant-numeric: tabular-nums; }
.cl-sub { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.cl-ops { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); }
.cl-btn { margin: 0; min-height: var(--zz-op-min); }
.cl-run-wrap { display: inline-flex; }
.cl-hist { font-size: var(--zz-fs-13); }
.cl-hist summary { min-height: var(--zz-op-min); display: flex; align-items: center; cursor: pointer; color: var(--zz-text-secondary); }
.cl-hist ul { margin: 0; padding: 0; list-style: none; max-height: 200px; overflow: auto; }
.cl-hist li { display: flex; justify-content: space-between; gap: var(--zz-space-12); padding: var(--zz-space-4) 0; border-bottom: 1px dashed var(--zz-border); font-variant-numeric: tabular-nums; }
.cl-hist .amt { font-weight: 600; }
@media (max-width: 1023.98px) {
  .cl-ops .el-button { flex: 1 1 40%; }
  .cl-run-wrap { flex: 1 1 40%; }
  .cl-run-wrap .el-button { width: 100%; }
}
</style>
