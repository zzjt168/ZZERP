<script setup>
// 系统初始化（最高危，仅老板 erp.operators）：清空泽众账套里的业务数据（可选连商品 / 往来档案一起清），不碰管家婆、不碰操作员 / 权限 / 设置。
// 流程：选范围 → 看「将清空多少行 / 保留什么」预览 → 勾风险提示 + 输入「确认初始化」+ 再输入账套库名 → 系统先自动备份，再在一个事务里清空（失败整体回滚）。
defineOptions({ name: 'SystemInit' });
import { computed, onActivated, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import DangerConfirm from '@/components/DangerConfirm.vue';
import { fetchInitPreview, fetchInitStatus, runInit } from '@/api/systemTools';
import { BACKUP_PAGE, INIT_PAGE as P, INIT_WORD, SYSTEM_OWNER_PERM, backupFreshness, initAcks } from '@/api/adapters/systemTools';
import { useAuthStore } from '@/stores/auth';
import { notifyError, notifySuccess } from '@/utils/notify';

const auth = useAuthStore();
const router = useRouter();
const isOwner = computed(() => auth.can(SYSTEM_OWNER_PERM));

const status = ref(null);
const preview = ref(null);
const mode = ref('business');
const loading = ref(false);
const loadError = ref('');
const result = ref(null);
let seq = 0;

const fresh = computed(() => backupFreshness(status.value && status.value.latestBackup ? status.value.latestBackup.createdAt : ''));

async function loadPreview() {
  if (!isOwner.value) return;
  const my = ++seq;
  loading.value = true;
  try {
    const p = await fetchInitPreview(mode.value);
    if (my === seq) preview.value = p;
  } catch (e) {
    if (my === seq) {
      preview.value = null;
      loadError.value = e.message;
    }
  } finally {
    if (my === seq) loading.value = false;
  }
}
async function load() {
  if (!isOwner.value) return;
  loadError.value = '';
  try {
    status.value = await fetchInitStatus();
  } catch (e) {
    status.value = null;
    loadError.value = e.message;
    return;
  }
  await loadPreview();
}
watch(mode, loadPreview);

const dlg = reactive({ open: false, busy: false });
const acks = computed(() => initAcks({ mode: mode.value, hasBusiness: !!(status.value && status.value.hasBusiness), hasArchives: !!(status.value && status.value.hasArchives) }));
const extra = computed(() => ({ label: '再输入要初始化的账套库名', expected: status.value ? status.value.dbName : '' }));
const canRun = computed(() => isOwner.value && !!status.value && !!preview.value && preview.value.totalRows > 0 && !loading.value);
const lines = computed(() => [
  `范围：${preview.value ? preview.value.label : ''}，共清空 ${preview.value ? preview.value.totalRows : 0} 行数据（见页面上的预览表）。`,
  '执行前系统自动备份当前账套；备份不成功则不会初始化。清空在一个事务里完成，中途失败会整体回滚。',
  '不会动：操作员 / 岗位权限、系统设置、仓库档案，也不会动管家婆。',
  '初始化后单据编号从 0001 重新开始；可用「期初开账」或「吸收管家婆」重新建账。',
]);

async function onConfirm({ checked }) {
  dlg.busy = true;
  try {
    result.value = await runInit({
      mode: mode.value,
      confirm: INIT_WORD,
      dbName: status.value.dbName,
      ackBusiness: !!checked.ack_business,
      ackArchives: !!checked.ack_archives,
    });
    dlg.open = false;
    notifySuccess('系统初始化完成');
    await load();
  } catch (e) {
    notifyError(e);
  } finally {
    dlg.busy = false;
  }
}

onActivated(load);
</script>

<template>
  <div class="zz-page si" data-init>
    <h2 class="zz-page-title">{{ P.title }}</h2>
    <p class="zz-page-hint si-warn">高危操作：会清空账套里的业务数据，只有老板能用。执行前请先确认已有可用备份。</p>
    <el-alert v-if="!isOwner" title="仅老板可操作系统初始化" type="warning" show-icon :closable="false" data-si-deny />
    <el-alert v-else-if="loadError" :title="loadError" type="error" show-icon :closable="false" />

    <template v-if="isOwner && status">
      <section class="si-sec" data-si-status>
        <h3 class="si-h">当前账套</h3>
        <div class="si-grid">
          <div><span class="k">库</span><code>{{ status.dbName }}</code>（{{ status.sizeText }}）</div>
          <div><span class="k">商品</span>{{ status.products }}</div>
          <div><span class="k">客户 / 供应商</span>{{ status.partners }}</div>
          <div><span class="k">单据</span>{{ status.documents }}（已过账 {{ status.confirmed }}）</div>
          <div><span class="k">库存记录</span>{{ status.inventory }}</div>
          <div><span class="k">账套状态</span><b :class="status.hasBusiness ? 'biz' : ''">{{ status.hasBusiness ? '已有业务数据' : '空账套（没有单据 / 库存）' }}</b></div>
        </div>
        <p class="si-fresh" :class="fresh.level" data-si-fresh>
          {{ fresh.text }}
          <el-link type="primary" underline="never" data-si-goto-backup @click="router.push(BACKUP_PAGE.path)">去数据备份/还原</el-link>
        </p>
      </section>

      <section class="si-sec">
        <h3 class="si-h">1. 选择初始化范围</h3>
        <el-radio-group v-model="mode" class="si-modes" data-si-modes>
          <el-radio v-for="m in status.modes" :key="m.value" :value="m.value" border class="si-mode" :data-si-mode="m.value">
            <span class="si-mode-t">{{ m.label }}</span>
            <span class="si-mode-d">{{ m.desc }}</span>
          </el-radio>
        </el-radio-group>
      </section>

      <section class="si-sec" data-si-preview>
        <h3 class="si-h">2. 预览影响（此刻还没有改动任何数据）</h3>
        <div v-loading="loading">
          <template v-if="preview">
            <table class="si-tbl">
              <thead><tr><th>将清空</th><th>行数</th></tr></thead>
              <tbody>
                <tr v-for="r in preview.rows" :key="r.key"><td>{{ r.label }}</td><td>{{ r.rows }}</td></tr>
                <tr class="total"><td>合计</td><td data-si-total>{{ preview.totalRows }}</td></tr>
              </tbody>
            </table>
            <p class="si-keep"><b>保留：</b>{{ preview.keep.join('；') }}</p>
          </template>
        </div>
      </section>

      <section class="si-sec">
        <h3 class="si-h">3. 执行</h3>
        <el-button class="si-btn" type="danger" :disabled="!canRun" data-si-run @click="dlg.open = true">执行系统初始化…</el-button>
        <p v-if="preview && preview.totalRows === 0" class="si-note">这个范围下没有可清理的数据，无需初始化。</p>
        <el-alert v-if="result" type="success" show-icon :closable="false" class="si-result" data-si-result>
          <template #title>初始化完成：{{ result.label }}，共清空 {{ result.total }} 行</template>
          <div>{{ result.deleted.map((d) => `${d.label} ${d.rows}`).join('；') }}</div>
          <div v-if="result.backup">执行前备份点：<code>{{ result.backup.id }}</code>。要撤回，到「数据备份/还原」还原它。</div>
        </el-alert>
      </section>
    </template>

    <DangerConfirm
      v-model="dlg.open"
      title="确认系统初始化"
      :summary="`即将清空账套数据（${preview ? preview.label : ''}），这是最高危操作。`"
      :lines="lines"
      :acks="acks"
      :word="INIT_WORD"
      :extra="extra"
      confirm-text="执行初始化"
      :busy="dlg.busy"
      @confirm="onConfirm"
    />
  </div>
</template>

<style scoped>
.si { max-width: 880px; }
.si-warn { color: var(--zz-danger); font-weight: 600; }
.si-sec { margin-top: var(--zz-space-16); padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; }
.si-h { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.si-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: var(--zz-space-8) var(--zz-space-16); font-size: var(--zz-fs-13); }
.si-grid .k { margin-right: var(--zz-space-8); color: var(--zz-text-secondary); }
.si-grid b.biz { color: var(--zz-danger); }
.si-grid code, .si-result code { font-size: var(--zz-fs-12); word-break: break-all; }
.si-fresh { margin: var(--zz-space-8) 0 0; font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.si-fresh.none, .si-fresh.old { color: var(--zz-warn-text); font-weight: 600; }
.si-modes { display: flex; flex-direction: column; align-items: stretch; gap: var(--zz-space-8); }
.si-mode { height: auto; min-height: var(--zz-op-min); margin: 0; padding: var(--zz-space-8) var(--zz-space-12); white-space: normal; display: flex; align-items: flex-start; }
.si-mode :deep(.el-radio__label) { display: flex; flex-direction: column; gap: 2px; white-space: normal; line-height: 1.5; }
.si-mode-t { font-weight: 600; font-size: var(--zz-fs-14); }
.si-mode-d { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.si-tbl { width: 100%; border-collapse: collapse; font-size: var(--zz-fs-13); font-variant-numeric: tabular-nums; }
.si-tbl th, .si-tbl td { padding: var(--zz-space-4) var(--zz-space-8); border-bottom: 1px solid var(--zz-border); text-align: right; }
.si-tbl th:first-child, .si-tbl td:first-child { text-align: left; }
.si-tbl tr.total td { font-weight: 700; color: var(--zz-danger); }
.si-keep { margin: var(--zz-space-8) 0 0; font-size: var(--zz-fs-13); color: var(--zz-text-secondary); line-height: 1.6; }
.si-btn { margin: 0; min-height: var(--zz-op-min); }
.si-note { margin: var(--zz-space-8) 0 0; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.si-result { margin-top: var(--zz-space-12); }
@media (max-width: 1023.98px) {
  .si-btn { width: 100%; }
}
</style>
