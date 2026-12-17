<script setup>
// 吸收管家婆：只读管家婆、写泽众本地库的一键全量同步，仅老板（erp.gjp.sync）可用，耗时约 1~5 分钟。
import { computed, ref, onMounted } from 'vue';
import { absorbGjp } from '@/api/smart';
import { useAuthStore } from '@/stores/auth';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { checkGjpStatus } from '@/api/smart'; // 新增：检查管家婆状态

const emit = defineEmits(['done']);
const auth = useAuthStore();
const canSync = computed(() => auth.can('erp.gjp.sync'));
const running = ref(false);
const result = ref('');
const failed = ref(false);
const gjpStatus = ref({ ok: false, message: '', code: '' });

// 检查管家婆状态
async function checkGjpStatusAndSet() {
  try {
    const status = await checkGjpStatus();
    gjpStatus.value = status;
  } catch (e) {
    gjpStatus.value = { ok: false, message: '检查失败: ' + e.message, code: 'error' };
  }
}

// 组件挂载时检查管家婆状态
onMounted(() => {
  checkGjpStatusAndSet();
});

async function onRun() {
  // 如果管家婆 API 不可用，提示用户
  if (!gjpStatus.value.ok) {
    notifyError('管家婆 API 暂不可用：' + gjpStatus.value.message);
    return;
  }
  
  if (running.value || !canSync.value) return;
  const ok = await confirmAction({
    title: '同步管家婆数据',
    message: '将从管家婆全量拉取单据与档案，复制到泽众本地库（只读管家婆，不会写回管家婆）。约需 1~5 分钟，期间请勿关闭页面。',
    confirmText: '开始同步',
  });
  if (!ok) return;
  running.value = true;
  failed.value = false;
  result.value = '正在同步…请勿关闭（约 1～5 分钟）';
  try {
    result.value = `同步完成：${await absorbGjp()}`;
    notifySuccess('管家婆数据已同步');
    emit('done');
  } catch (e) {
    failed.value = true;
    result.value = `同步失败：${e.message}`;
    notifyError(e);
  } finally {
    running.value = false;
  }
}
</script>

<template>
  <div class="ab" data-absorb-panel>
    <h4 class="ab-h">同步管家婆数据</h4>
    <p class="ab-hint">从管家婆全量复制到泽众本地（只读管家婆，不写回）。仅老板可用；期间页面可能暂时没有动静，请等完成提示。</p>
    <el-button type="primary" :loading="running" :disabled="!canSync" data-absorb-run @click="onRun">{{ running ? '同步中…' : '同步管家婆数据' }}</el-button>
    <span v-if="!canSync" class="ab-hint ab-deny" data-absorb-deny>您的岗位没有同步权限（仅老板）</span>
    <p v-if="result" class="ab-result" :class="{ 'is-err': failed }" data-absorb-result>{{ result }}</p>
  </div>
</template>

<style scoped>
.ab { padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; grid-column: 1 / -1; }
.ab-h { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.ab-hint { margin: 0 0 var(--zz-space-8); color: var(--zz-text-secondary); font-size: var(--zz-fs-12); line-height: 1.6; }
.ab-deny { margin-left: var(--zz-space-8); }
.ab-result { margin: var(--zz-space-8) 0 0; font-size: var(--zz-fs-14); color: var(--zz-success-text); }
.ab-result.is-err { color: var(--zz-danger); }
</style>
