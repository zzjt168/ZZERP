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
const gjpStatus = ref({ ok: false, message: '', code: '', checking: false });
const gjpStatusDetail = ref({});

// 检查管家婆状态
async function checkGjpStatusAndSet() {
  gjpStatus.value.checking = true;
  try {
    const status = await checkGjpStatus();
    gjpStatus.value = status;
    gjpStatusDetail.value = status;
  } catch (e) {
    gjpStatus.value = { ok: false, message: '检查失败: ' + e.message, code: 'error', checking: false };
    gjpStatusDetail.value = { error: e.message };
  } finally {
    gjpStatus.value.checking = false;
  }
}

// 处理打开管家婆登录页
function handleOpenGjpLogin() {
  // 打开管家婆登录页的逻辑
  window.open('https://www.guanjiapo.com', '_blank');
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
    <div class="ab-header">
      <h4 class="ab-h">同步管家婆数据</h4>
      <div v-if="gjpStatus.ok" class="ab-status ab-status-ok">
        <span class="ab-status-dot"></span>
        <span>管家婆 API 正常</span>
      </div>
      <div v-else-if="gjpStatus.checking" class="ab-status ab-status-checking">
        <span class="ab-status-dot ab-status-dot-spin"></span>
        <span>检查中...</span>
      </div>
      <div v-else class="ab-status ab-status-error">
        <span class="ab-status-dot"></span>
        <span>管家婆 API 异常</span>
      </div>
    </div>
    
    <p class="ab-hint">从管家婆全量复制到泽众本地（只读管家婆，不写回）。仅老板可用；期间页面可能暂时没有动静，请等完成提示。</p>
    
    <div v-if="!gjpStatus.ok && !gjpStatus.checking" class="ab-error-detail">
      <p class="ab-error-text">{{ gjpStatus.message }}</p>
      <div v-if="gjpStatusDetail.expired" class="ab-error-suggest">
        <el-icon color="#f56c6c"><WarningFilled /></el-icon>
        <span>管家婆登录可能已过期，请重新登录</span>
      </div>
    </div>
    
    <el-button type="primary" :loading="running || gjpStatus.checking" :disabled="!canSync || !gjpStatus.ok" data-absorb-run @click="onRun">
      {{ running ? '同步中…' : '同步管家婆数据' }}
    </el-button>
    <span v-if="!canSync" class="ab-hint ab-deny" data-absorb-deny>您的岗位没有同步权限（仅老板）</span>
    <p v-if="result" class="ab-result" :class="{ 'is-err': failed }" data-absorb-result>{{ result }}</p>
    
    <div v-if="!gjpStatus.ok && !gjpStatus.checking" class="ab-actions">
      <el-button size="small" @click="checkGjpStatusAndSet">重新检查</el-button>
      <el-button size="small" type="info" @click="handleOpenGjpLogin">打开管家婆登录页</el-button>
    </div>
  </div>
</template>

<style scoped>
.ab { padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; grid-column: 1 / -1; }
.ab-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: var(--zz-space-8); }

.ab-h { margin: 0; font-size: var(--zz-fs-14); font-weight: 600; }

/* 状态指示器 */
.ab-status { display: flex; align-items: center; gap: var(--zz-space-4); font-size: var(--zz-fs-12); }
.ab-status-dot { width: 8px; height: 8px; border-radius: 50%; background-color: var(--zz-text-secondary); }
.ab-status-dot-spin { animation: spin 1s linear infinite; }

.ab-status-ok .ab-status-dot { background-color: var(--zz-success); }
.ab-status-checking .ab-status-dot { background-color: var(--zz-warning); }
.ab-status-error .ab-status-dot { background-color: var(--zz-danger); }

@keyframes spin { 100% { transform: rotate(360deg); } }

.ab-hint { margin: 0 0 var(--zz-space-8); color: var(--zz-text-secondary); font-size: var(--zz-fs-12); line-height: 1.6; }
.ab-deny { margin-left: var(--zz-space-8); }
.ab-result { margin: var(--zz-space-8) 0 0; font-size: var(--zz-fs-14); color: var(--zz-success-text); }
.ab-result.is-err { color: var(--zz-danger); }

/* 错误详情 */
.ab-error-detail { margin: var(--zz-space-8) 0; padding: var(--zz-space-8); background: var(--zz-error-bg); border-radius: 4px; }
.ab-error-text { margin: 0 0 var(--zz-space-4); color: var(--zz-danger); font-size: var(--zz-fs-12); word-break: break-all; }
.ab-error-suggest { display: flex; align-items: center; gap: var(--zz-space-4); color: var(--zz-danger); font-size: var(--zz-fs-12); }

/* 操作按钮 */
.ab-actions { margin-top: var(--zz-space-8); display: flex; gap: var(--zz-space-8); }
</style>
