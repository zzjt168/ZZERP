<script setup>
// 数据备份 / 还原（高危，仅老板 erp.operators）：备份 = 对泽众账套库做一致性副本（sqlite 在线备份，不停服务）；
// 还原 = 先看「当前 vs 备份」对照 → 勾风险提示 + 输入「确认还原」→ 系统先自动备份当前账套，再把所选备份写回。
// 还原错了可再还原到那个「还原前自动备份」。只动泽众自己的 zezong_erp.db，不碰管家婆；上传文件 / 审批库 / 登录会话不在备份范围。
defineOptions({ name: 'SystemBackup' });
import { computed, onActivated, reactive, ref, watch } from 'vue';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import DangerConfirm from '@/components/DangerConfirm.vue';
import { buildGroupTags } from '@/components/list/filterBar';
import { createBackup, fetchBackups, fetchRestorePreview, restoreBackup } from '@/api/systemTools';
import { BACKUP_KIND_OPTIONS, BACKUP_PAGE as P, RESTORE_WORD, SYSTEM_OWNER_PERM, backupFreshness, filterBackups } from '@/api/adapters/systemTools';
import { useClientPage } from '@/composables/useClientPage';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { useAuthStore } from '@/stores/auth';
import { notifyError, notifySuccess } from '@/utils/notify';

const auth = useAuthStore();
const wide = useIsWide();
const isOwner = computed(() => auth.can(SYSTEM_OWNER_PERM));

const keyword = ref('');
const bar = ref({ kind: '' });
const barGroups = [{ key: 'kind', label: '类型', options: BACKUP_KIND_OPTIONS }];
const tags = computed(() => buildGroupTags(barGroups, bar.value));

const data = ref({ rows: [], current: null, events: [] });
const loading = ref(false);
const loadError = ref('');
const label = ref('');
const making = ref(false);
const result = ref(null);
let seq = 0;

const shown = computed(() => filterBackups(data.value.rows, { q: keyword.value, kind: bar.value.kind }));
const list = useClientPage(shown, wide);
const { rows, page, pageSize } = list;
const fresh = computed(() => backupFreshness(data.value.rows[0] ? data.value.rows[0].createdAt : ''));

const columns = [
  { prop: 'createdAt', label: '备份时间', width: 170, locked: 'left', sortable: 'custom', card: 'title' },
  { prop: 'seq', label: '序号', width: 70, align: 'center', index: true },
  { prop: 'kindLabel', label: '类型', width: 140, sortable: 'custom', card: 'sub' },
  { prop: 'label', label: '备注', minWidth: 180 },
  { prop: 'summary', label: '内容', minWidth: 240, card: 'sub' },
  { prop: 'sizeText', label: '大小', width: 100, align: 'right' },
  { prop: 'createdBy', label: '操作人', width: 100, sortable: 'custom' },
  { prop: 'ops', label: '操作', width: 130, locked: 'right', className: 'col-ops', noTooltip: true },
];

async function load() {
  if (!isOwner.value) return;
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const d = await fetchBackups();
    if (my !== seq) return;
    data.value = d;
    list.clamp();
  } catch (e) {
    if (my !== seq) return;
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}
const onSearch = () => list.reset();
function clearTag(key) {
  bar.value = { ...bar.value, [key]: '' };
  onSearch();
}
function clearTags() {
  bar.value = { kind: '' };
  onSearch();
}
watch(bar, onSearch, { deep: true });

async function onBackup() {
  if (making.value) return;
  making.value = true;
  try {
    const b = await createBackup(label.value.trim());
    label.value = '';
    result.value = { type: 'success', title: `已备份：${b.id}`, detail: `${b.summary} · ${b.sizeText}` };
    notifySuccess('备份完成');
    await load();
  } catch (e) {
    notifyError(e);
  } finally {
    making.value = false;
  }
}

const rs = reactive({ open: false, busy: false, loadingId: '', row: null, preview: null });
async function openRestore(row) {
  if (rs.loadingId) return;
  rs.loadingId = row.id;
  try {
    rs.preview = await fetchRestorePreview(row.id);
    rs.row = row;
    rs.open = true;
  } catch (e) {
    notifyError(e);
  } finally {
    rs.loadingId = '';
  }
}
const restoreLines = computed(() => [
  '会用所选备份覆盖当前账套：备份之后新增 / 修改的单据、档案、库存都会回到备份时的样子。',
  '执行前系统会先自动备份当前账套（类型「还原前自动备份」），还原错了可以再还原回去。',
  '只还原泽众账套库；管家婆不受影响，文件上传、审批库、登录会话不在备份范围。',
]);
const restoreAcks = [{ key: 'overwrite', label: '我知道还原会覆盖当前账套，备份之后录入的业务数据会回退' }];

async function onRestore() {
  rs.busy = true;
  try {
    const r = await restoreBackup(rs.row.id, { confirm: RESTORE_WORD, ack: true });
    rs.open = false;
    result.value = {
      type: 'warning',
      title: `已还原到 ${r.restored.id}`,
      detail: `现在账套：${r.current.documents} 张单据 · ${r.current.products} 个商品 · ${r.current.partners} 个往来。如果还原错了，可再还原到「${r.preBackup.id}」（还原前自动备份）。`,
    };
    notifySuccess('已还原');
    await load();
  } catch (e) {
    notifyError(e);
  } finally {
    rs.busy = false;
  }
}

onActivated(load);
useHotkeys({ F5: () => load() });
</script>

<template>
  <div class="so sb" data-backup>
    <div class="sb-head">
      <p class="sb-hint">对泽众账套库做备份 / 还原（不动管家婆）。备份文件存在服务器 <code>_系统/backups/</code>，与账套同一块盘——它能防误操作，不能防硬盘损坏，生产另有定时复制资料库目录。</p>
      <el-alert v-if="!isOwner" title="仅老板可操作账套备份 / 还原" type="warning" show-icon :closable="false" data-sb-deny />
      <el-alert v-else-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <template v-if="isOwner">
        <div v-if="data.current" class="sb-cur" data-sb-current>
          <span>账套库 <code>{{ data.current.dbName }}</code>（{{ data.current.sizeText }}）</span>
          <span>{{ data.current.documents }} 张单据 · {{ data.current.products }} 个商品 · {{ data.current.partners }} 个往来 · {{ data.current.inventory }} 条库存</span>
        </div>
        <p class="sb-fresh" :class="fresh.level" data-sb-fresh>{{ fresh.text }}</p>
        <div class="sb-make">
          <el-input v-model="label" class="sb-label" maxlength="60" placeholder="备注（可选，如：月结前）" clearable data-sb-label @keyup.enter="onBackup" />
          <el-button class="sb-btn" type="primary" :loading="making" data-sb-make @click="onBackup">立即备份</el-button>
          <el-button class="sb-btn" :loading="loading" data-sb-refresh @click="load">刷新</el-button>
        </div>
        <el-alert v-if="result" :type="result.type" show-icon :closable="false" :title="result.title" :description="result.detail" data-sb-result />
        <details v-if="data.events.length" class="sb-events" data-sb-events>
          <summary>最近操作记录（{{ data.events.length }} 条）</summary>
          <ul>
            <li v-for="e in data.events" :key="e.key" :class="{ fail: !e.ok }">
              <span>{{ e.at }}</span><b>{{ e.actionLabel }}{{ e.ok ? '' : '（失败）' }}</b><span>{{ e.user }}</span><span class="d">{{ e.detail }}</span>
            </li>
          </ul>
        </details>
      </template>
    </div>

    <ListFilterBar
      v-model:keyword="keyword"
      v-model:filters="bar"
      placeholder="搜索 备注 / 编号 / 操作人"
      :groups="barGroups"
      :show-add="false"
      :show-scan="false"
      :show-export="false"
      :tags="tags"
      @search="onSearch"
      @clear-tag="clearTag"
      @clear-tags="clearTags"
    />

    <div class="so-table">
      <AppList
        :table-key="P.tableKey"
        :columns="columns"
        :data="rows"
        :loading="loading"
        row-key="id"
        :table-click="false"
        :empty-text="isOwner ? (data.rows.length ? '没有符合筛选的备份' : '还没有备份，点「立即备份」创建第一个') : '无权限'"
        @sort-change="list.onSort"
      >
        <template #col-seq="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
        <template #col-ops="{ row }">
          <el-button class="zz-op" plain type="danger" :loading="rs.loadingId === row.id" data-sb-restore @click.stop="openRestore(row)">还原…</el-button>
        </template>
      </AppList>
    </div>

    <div class="so-pager">
      <span class="so-total">共 {{ shown.length }} 个备份</span>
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
      v-model="rs.open"
      title="确认还原账套"
      :summary="rs.row ? `将把账套还原到 ${rs.row.createdAt} 的备份（${rs.row.kindLabel}${rs.row.label ? '：' + rs.row.label : ''}）。` : ''"
      :lines="restoreLines"
      :acks="restoreAcks"
      :word="RESTORE_WORD"
      confirm-text="还原账套"
      :busy="rs.busy"
      @confirm="onRestore"
    >
      <div v-if="rs.preview" class="sb-pv" data-sb-preview>
        <table>
          <thead><tr><th>项目</th><th>现在</th><th>还原后</th></tr></thead>
          <tbody>
            <tr v-for="r in rs.preview.rows" :key="r.key"><td>{{ r.label }}</td><td>{{ r.current }}</td><td :class="{ chg: r.delta !== 0 }">{{ r.backup }}</td></tr>
          </tbody>
        </table>
        <ul v-if="rs.preview.warnings.length" class="sb-warn" data-sb-warnings>
          <li v-for="w in rs.preview.warnings" :key="w">{{ w }}</li>
        </ul>
      </div>
    </DangerConfirm>
  </div>
</template>

<style scoped>
.so { display: flex; flex-direction: column; height: 100%; min-height: 0; margin: calc(-1 * var(--zz-page-pad-x)); background: #fff; }
.so-table { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.so-table > .bt { flex: 1; }
.so-pager { flex-shrink: 0; position: sticky; bottom: 0; display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-12); padding: var(--zz-space-8) var(--zz-page-pad-x); border-top: 1px solid var(--zz-border); background: #fff; }
.so-total { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.sb-head { flex-shrink: 0; display: flex; flex-direction: column; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-page-pad-x); border-bottom: 1px solid var(--zz-border); }
.sb-hint { margin: 0; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); line-height: 1.6; }
.sb-hint code, .sb-cur code { font-size: var(--zz-fs-12); background: var(--zz-bg-subtle, #f5f5f5); padding: 0 4px; border-radius: 3px; }
.sb-cur { display: flex; flex-wrap: wrap; gap: var(--zz-space-4) var(--zz-space-16); font-size: var(--zz-fs-13); }
.sb-fresh { margin: 0; font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.sb-fresh.none, .sb-fresh.old { color: var(--zz-warn-text); font-weight: 600; }
.sb-make { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); align-items: center; }
.sb-label { flex: 1 1 220px; min-width: 0; }
.sb-btn { margin: 0; min-height: var(--zz-op-min); }
.sb-events { font-size: var(--zz-fs-12); }
.sb-events summary { min-height: var(--zz-op-min); display: flex; align-items: center; cursor: pointer; color: var(--zz-text-secondary); }
.sb-events ul { margin: 0; padding: 0; list-style: none; max-height: 180px; overflow: auto; }
.sb-events li { display: flex; flex-wrap: wrap; gap: var(--zz-space-4) var(--zz-space-12); padding: var(--zz-space-4) 0; border-bottom: 1px dashed var(--zz-border); }
.sb-events li.fail b { color: var(--zz-danger); }
.sb-events .d { color: var(--zz-text-secondary); word-break: break-all; }
.sb-pv table { width: 100%; border-collapse: collapse; font-size: var(--zz-fs-13); font-variant-numeric: tabular-nums; }
.sb-pv th, .sb-pv td { padding: var(--zz-space-4) var(--zz-space-8); border-bottom: 1px solid var(--zz-border); text-align: right; }
.sb-pv th:first-child, .sb-pv td:first-child { text-align: left; }
.sb-pv td.chg { color: var(--zz-danger); font-weight: 600; }
.sb-warn { margin: var(--zz-space-8) 0 0; padding-left: 1.2em; color: var(--zz-warn-text); font-size: var(--zz-fs-13); line-height: 1.6; }
@media (max-width: 1023.98px) {
  .sb-make .el-button { flex: 1 1 40%; }
}
</style>
