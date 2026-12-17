<script setup>
// AI 优化闭环 · 找数据
// 显示同步水位、覆盖率、最后同步时间，引导用户进行下一步
import { ref, computed, onMounted } from 'vue';
import { essenceFindData, essenceSyncState, absorbGjp } from '@/api/smart';
import { notifySuccess, notifyError } from '@/utils/notify';
import { confirmAction } from '@/utils/confirmAction';

const props = defineProps({
  coverPct: { type: Number, default: null },
  lastSync: { type: String, default: null },
  syncRunning: { type: Boolean, default: false },
  lastError: { type: String, default: null },
  sessionExpired: { type: Boolean, default: false },
  sessionHint: { type: String, default: '' },
  gaps: { type: Array, default: () => [] },
});

const emit = defineEmits(['data-updated', 'sync-started', 'sync-completed']);

const loading = ref(false);
const showingGaps = ref(false);

// 计算同步覆盖率状态
const coverageStatus = computed(() => {
  const pct = props.coverPct ?? 0;
  if (pct >= 100) return { type: 'success', label: '100% 覆盖', icon: '✅' };
  if (pct >= 99.5) return { type: 'warning', label: `${pct.toFixed(1)}% 覆盖`, icon: '⚠️' };
  return { type: 'danger', label: `${pct.toFixed(1)}% 覆盖`, icon: '❌' };
});

// 是否显示补同步按钮
const showSyncButton = computed(() => {
  return props.coverPct < 100 || props.sessionExpired || props.lastError;
});

// 处理同步按钮点击
async function onSync() {
  if (props.sessionExpired) {
    emit('sync-started');
    notifyError('管家婆登录已过期，请先重新登录');
    return;
  }
  
  if (props.syncRunning) return;
  
  try {
    emit('sync-started');
    loading.value = true;
    const result = await absorbGjp();
    notifySuccess('同步完成');
    emit('sync-completed');
  } catch (e) {
    notifyError(e.message || '同步失败');
  } finally {
    loading.value = false;
  }
}

// 是否显示缺口提示
const showGapsHint = computed(() => props.gaps && props.gaps.length > 0 && props.coverPct < 100);

// 显示缺口详情
function toggleGaps() {
  showingGaps.value = !showingGaps.value;
}
</script>

<template>
  <div class="ai-panel ai-panel-find" data-panel="find">
    <div class="ai-panel-header">
      <h4 class="ai-panel-title">找数据</h4>
      <div class="ai-panel-subtitle">检查同步水位与数据完整性</div>
    </div>

    <div class="ai-panel-content">
      <!-- 同步状态卡片 -->
      <div class="ai-card" :class="coverageStatus.type">
        <div class="ai-card-header">
          <div class="ai-card-icon">{{ coverageStatus.icon }}</div>
          <div class="ai-card-title">同步水位</div>
        </div>
        <div class="ai-card-body">
          <div class="ai-card-text">
            <div class="ai-card-label">覆盖率</div>
            <div class="ai-card-value">{{ coverageStatus.label }}</div>
          </div>
          
          <div class="ai-card-divider"></div>
          
          <div class="ai-card-text">
            <div class="ai-card-label">最后同步</div>
            <div class="ai-card-value">{{ lastSync || '从未同步' }}</div>
          </div>
          
          <div v-if="lastError" class="ai-card-error">
            <span class="ai-card-error-icon">⚠️</span>
            <span class="ai-card-error-text">{{ lastError }}</span>
          </div>
          
          <div v-if="sessionExpired" class="ai-card-error">
            <span class="ai-card-error-icon">🔒</span>
            <span class="ai-card-error-text">{{ sessionHint }}</span>
          </div>
        </div>
      </div>

      <!-- 缺口提示 -->
      <div v-if="showGapsHint" class="ai-gaps-hint">
        <span class="ai-gaps-icon">🔍</span>
        <span class="ai-gaps-text">发现 {{ gaps.length }} 个数据缺口</span>
        <el-button type="primary" size="small" @click="toggleGaps">
          {{ showingGaps ? '收起' : '查看' }}
        </el-button>
      </div>

      <div v-if="showingGaps" class="ai-gaps-list">
        <div
          v-for="(gap, idx) in gaps"
          :key="idx"
          class="ai-gap-item"
        >
          <div class="ai-gap-kind">{{ gap.kind }}</div>
          <div class="ai-gap-details">
            <span>需补跑 {{ gap.missing_count || 0 }} 张单</span>
            <span>最近 {{ gap.last_sync || '从未同步' }}</span>
          </div>
        </div>
      </div>

      <!-- 同步按钮 -->
      <div class="ai-panel-actions">
        <el-button
          type="primary"
          :loading="loading || syncRunning"
          :disabled="sessionExpired"
          @click="onSync"
        >
          {{ sessionExpired ? '请重新登录' : (syncRunning ? '同步中…' : '立即同步') }}
        </el-button>
        
        <el-button v-if="!syncRunning && !sessionExpired" @click="$emit('go-direction')">
          下一步：找方向
        </el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ai-panel-find {
  grid-column: 1 / -1;
}

.ai-card {
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 8px;
  padding: var(--zz-space-16);
  margin-bottom: var(--zz-space-12);
}

.ai-card-header {
  display: flex;
  align-items: center;
  margin-bottom: var(--zz-space-12);
}

.ai-card-icon {
  font-size: var(--zz-fs-16);
  margin-right: var(--zz-space-8);
}

.ai-card-title {
  font-weight: 600;
}

.ai-card-body {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--zz-space-12);
}

.ai-card-text {
  display: flex;
  flex-direction: column;
}

.ai-card-label {
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
  margin-bottom: var(--zz-space-4);
}

.ai-card-value {
  font-size: var(--zz-fs-16);
  font-weight: 600;
}

.ai-card-divider {
  width: 100%;
  height: 1px;
  background: var(--zz-border);
  margin: var(--zz-space-8) 0;
}

.ai-card-error {
  display: flex;
  align-items: center;
  color: var(--zz-danger);
  margin-top: var(--zz-space-8);
}

.ai-card-error-icon {
  margin-right: var(--zz-space-4);
}

.ai-card-error-text {
  font-size: var(--zz-fs-12);
}

.ai-gaps-hint {
  display: flex;
  align-items: center;
  padding: var(--zz-space-8) var(--zz-space-12);
  background: var(--zz-bg-warning-subtle);
  border-radius: 6px;
  margin-bottom: var(--zz-space-12);
}

.ai-gaps-icon {
  margin-right: var(--zz-space-8);
}

.ai-gaps-list {
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-8);
  margin-bottom: var(--zz-space-12);
}

.ai-gap-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--zz-space-8) var(--zz-space-12);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 6px;
}

.ai-gap-kind {
  font-weight: 500;
}

.ai-gap-details {
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
}

.ai-panel-actions {
  display: flex;
  gap: var(--zz-space-8);
  margin-top: var(--zz-space-16);
}
</style>
