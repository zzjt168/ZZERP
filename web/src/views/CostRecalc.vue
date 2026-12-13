<script setup>
// 成本重算（高危）：按近一年已过账进货加权平均回写商品成本。先预览（不写数据），再「执行重算」：
// 二次确认（勾风险提示 + 输确认词），执行前后端会先打一个「成本重算前」备份点，备份失败则不重算；
// 出问题可到「数据备份/还原」还原到该备份点（整库回退，会一并回退之后的业务数据）。
defineOptions({ name: 'CostRecalc' });
import { computed, onActivated, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import DangerConfirm from '@/components/DangerConfirm.vue';
import { buildGroupTags } from '@/components/list/filterBar';
import { previewCostRecalc, runCostRecalc } from '@/api/systemTools';
import { BACKUP_PAGE, COST_DIR_OPTIONS, COST_RECALC_PAGE as P, COST_RECALC_PERMS, COST_RECALC_WORD, SYSTEM_OWNER_PERM, filterCostRows } from '@/api/adapters/systemTools';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { downloadCsv } from '@/utils/csv';
import { notifyError, notifySuccess } from '@/utils/notify';

const auth = useAuthStore();
const router = useRouter();
const wide = useIsWide();
const canUse = computed(() => COST_RECALC_PERMS.some((p) => auth.can(p)));
const isOwner = computed(() => auth.can(SYSTEM_OWNER_PERM));

const keyword = ref('');
const bar = ref({ dir: '' });
const barGroups = [{ key: 'dir', label: '变动', options: COST_DIR_OPTIONS }];
const tags = computed(() => buildGroupTags(barGroups, bar.value));

const data = ref(null);
const loading = ref(false);
const loadError = ref('');
const result = ref(null);
let seq = 0;

const all = computed(() => (data.value ? data.value.rows : []));
const shown = computed(() => filterCostRows(all.value, { q: keyword.value, dir: bar.value.dir }));
const list = useClientPage(shown, wide);
const { rows, page, pageSize } = list;
const fmt = (n, d = 4) => Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 0, maximumFractionDigits: d });

const columns = [
  { prop: 'sku', label: '货号', width: 150, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'name', label: '品名', minWidth: 200, sortable: 'custom', card: 'sub' },
  { prop: 'oldCost', label: '原成本', width: 110, align: 'right', sortable: 'custom', formatter: (r) => fmt(r.oldCost) },
  { prop: 'newCost', label: '新成本', width: 110, align: 'right', sortable: 'custom', card: 'sub', formatter: (r) => fmt(r.newCost) },
  { prop: 'diff', label: '差额', width: 100, align: 'right', sortable: 'custom', formatter: (r) => (r.diff > 0 ? '+' : '') + fmt(r.diff) },
  { prop: 'pct', label: '幅度', width: 90, align: 'right', sortable: 'custom', formatter: (r) => (r.pct == null ? '—' : `${r.pct > 0 ? '+' : ''}${r.pct}%`) },
  { prop: 'inQty', label: '近一年进货量', width: 130, align: 'right', sortable: 'custom', formatter: (r) => fmt(r.inQty, 2) },
];

async function load() {
  if (!canUse.value) return;
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const d = await previewCostRecalc();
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
function onSearch() {
  list.reset();
}
function clearTag(key) {
  bar.value = { ...bar.value, [key]: '' };
  onSearch();
}
function clearTags() {
  bar.value = { dir: '' };
  onSearch();
}
watch(bar, onSearch, { deep: true });

const dlg = reactive({ open: false, busy: false });
const canRun = computed(() => canUse.value && !!data.value && data.value.changed > 0 && !loading.value);
const lines = computed(() => [
  `将把 ${data.value ? data.value.changed : 0} 个商品的成本价改写为「近一年已过账进货的加权平均价」（预览表里就是改写前后对照）。`,
  '执行前系统会先自动备份当前账套（「成本重算前」备份点）；备份不成功则不会重算。',
  '重算本身不能单独撤销；要撤回只能到「数据备份/还原」整库还原到该备份点，之后新开的单据也会一并回退。',
]);
const acks = [{ key: 'seen', label: '我已看过上面的预览，确认要改写这些商品的成本价' }];

async function onConfirm() {
  dlg.busy = true;
  try {
    const r = await runCostRecalc({ backup: true });
    result.value = r;
    dlg.open = false;
    notifySuccess(`成本已重算，更新 ${r.updated} 个商品`);
    await load();
  } catch (e) {
    notifyError(e);
  } finally {
    dlg.busy = false;
  }
}

const goReport = () => router.push('/stock/cost-report');
const goBackup = () => router.push(BACKUP_PAGE.path);

const CSV_HEAD = ['货号', '品名', '原成本', '新成本', '差额', '幅度%', '近一年进货量'];
function onExport() {
  if (!shown.value.length) return notifyError(new Error('当前没有可导出的记录'));
  downloadCsv(`成本重算预览_${new Date().toISOString().slice(0, 10)}.csv`, CSV_HEAD, list.sorted.value.map((r) => [r.sku, r.name, r.oldCost, r.newCost, r.diff, r.pct == null ? '' : r.pct, r.inQty]));
  notifySuccess(`已导出 ${shown.value.length} 条`);
}

onActivated(load);
useHotkeys({ F5: () => load() });
</script>

<template>
  <div class="so cr" data-cost-recalc>
    <div class="cr-head">
      <p class="cr-hint">对齐管家婆「数据处理」：按近一年已过账进货单加权平均回写商品成本；没有进货记录的商品不动。<b>先预览，再执行</b>，执行前自动留备份点。</p>
      <el-alert v-if="!canUse" title="您的岗位没有成本重算权限（需要库存写或商品写权限）" type="warning" show-icon :closable="false" data-cr-deny />
      <el-alert v-else-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <div v-if="data" class="cr-stats" data-cr-stats>
        <span>参与重算 <b data-cr-count>{{ data.count }}</b> 个商品</span>
        <span>成本会变化 <b class="chg" data-cr-changed>{{ data.changed }}</b> 个</span>
        <span>不变 <b>{{ Math.max(0, data.count - data.changed) }}</b> 个</span>
      </div>
      <p v-if="data && data.truncated" class="cr-warn">预览表只列变化最大的前 {{ data.rows.length }} 条，实际会更新全部 {{ data.changed }} 个。</p>
      <div class="cr-ops">
        <el-button class="cr-btn" :loading="loading" :disabled="!canUse" data-cr-refresh @click="load">重新预览</el-button>
        <el-button class="cr-btn" type="danger" :disabled="!canRun" data-cr-run @click="dlg.open = true">执行重算…</el-button>
        <el-button class="cr-btn" data-cr-report @click="goReport">查看成本报告</el-button>
      </div>
      <p v-if="canUse && data && data.changed === 0 && !loading" class="cr-hint">现在没有需要重算的商品：已有成本与近一年进货加权平均一致（或近一年没有进货）。</p>
      <el-alert v-if="result" type="success" show-icon :closable="false" class="cr-result" data-cr-result>
        <template #title>已重算：更新了 {{ result.updated }} 个商品的成本价</template>
        <div v-if="result.backup">备份点：<code>{{ result.backup.id }}</code>（{{ result.backup.summary }}）</div>
        <div v-if="result.backup">要撤回：到「数据备份/还原」选这个备份点还原（整库回退）。
          <el-link v-if="isOwner" type="primary" underline="never" data-cr-goto-backup @click="goBackup">去备份/还原</el-link>
          <span v-else>（还原仅老板可操作）</span>
        </div>
      </el-alert>
    </div>

    <ListFilterBar
      v-model:keyword="keyword"
      v-model:filters="bar"
      placeholder="搜索 货号 / 品名"
      :groups="barGroups"
      :show-add="false"
      :show-scan="false"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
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
        :empty-text="canUse ? (all.length ? '没有符合筛选的商品' : '近一年无可用进货成本') : '无权限'"
        @sort-change="list.onSort"
      >
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-newCost="{ row }"><b :class="['cr-new', row.dir]">{{ fmt(row.newCost) }}</b></template>
        <template #col-diff="{ row }"><span :class="['cr-diff', row.dir]">{{ (row.diff > 0 ? '+' : '') + fmt(row.diff) }}</span></template>
      </AppList>
    </div>

    <div class="so-pager">
      <span class="so-total">共 {{ shown.length }} 条<template v-if="data">（预览 {{ all.length }} / 参与 {{ data.count }}）</template></span>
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
      title="确认执行成本重算"
      summary="这会改写商品档案里的成本价，请再确认一遍。"
      :lines="lines"
      :acks="acks"
      :word="COST_RECALC_WORD"
      confirm-text="执行重算"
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
.cr-head { flex-shrink: 0; display: flex; flex-direction: column; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-page-pad-x); border-bottom: 1px solid var(--zz-border); }
.cr-hint { margin: 0; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); line-height: 1.6; }
.cr-hint b { color: var(--zz-danger); }
.cr-warn { margin: 0; font-size: var(--zz-fs-12); color: var(--zz-warn-text); }
.cr-stats { display: flex; flex-wrap: wrap; gap: var(--zz-space-8) var(--zz-space-16); font-size: var(--zz-fs-13); color: var(--zz-text-secondary); font-variant-numeric: tabular-nums; }
.cr-stats b { color: var(--zz-text); font-size: var(--zz-fs-14); }
.cr-stats b.chg { color: var(--zz-danger); }
.cr-ops { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); }
.cr-btn { margin: 0; min-height: var(--zz-op-min); }
.cr-result code { word-break: break-all; font-size: var(--zz-fs-12); }
.cr-new.up, .cr-diff.up { color: var(--zz-danger); }
.cr-new.down, .cr-diff.down { color: var(--zz-success-text, #2e7d32); }
@media (max-width: 1023.98px) {
  .cr-ops .el-button { flex: 1 1 40%; }
}
</style>
