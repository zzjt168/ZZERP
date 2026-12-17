<script setup>
// AI 优化闭环 · 找方向
// 显示问题清单，支持采纳/忽略，引导用户执行消灭问题
import { ref, computed, onMounted } from 'vue';
import { 
  essenceListIssues, 
  essenceGetIssueEvidence,
  essenceKill,
  essenceGetPlan,
  essenceReset,
  essenceFindData
} from '@/api/smart';
import { notifySuccess, notifyError } from '@/utils/notify';

const emit = defineEmits(['adopted-change', 'go-kill']);

const issues = ref([]);
const loading = ref(false);
const adoptedCount = ref(0);
const pendingCount = ref(0);
const ignoredCount = ref(0);
const step3Unlocked = ref(false);
const dataIncompleteHint = ref(false);

// 加载问题列表
async function loadIssues() {
  loading.value = true;
  try {
    const res = await essenceListIssues();
    if (res.ok) {
      issues.value = res.items || [];
      adoptedCount.value = res.adopted_count || 0;
      pendingCount.value = res.pending_count || 0;
      ignoredCount.value = res.ignored_count || 0;
      step3Unlocked.value = res.step3_unlocked || false;
      dataIncompleteHint.value = res.data_incomplete_hint || false;
    }
  } catch (e) {
    notifyError(e.message || '加载问题清单失败');
  } finally {
    loading.value = false;
  }
}

// 处理采纳/忽略
async function onDisposition(issue, action) {
  try {
    const res = await essenceKill(issue.issue_id, action);
    if (res.ok) {
      notifySuccess(action === 'adopt' ? '已采纳' : '已忽略');
      loadIssues();
    }
  } catch (e) {
    notifyError(e.message || '操作失败');
  }
}

// 进入消灭问题
function onGoKill() {
  if (!step3Unlocked.value) {
    notifyError('请先至少采纳一条问题');
    return;
  }
  emit('go-kill');
}

// 查看证据
async function onViewEvidence(issue) {
  try {
    const res = await essenceGetIssueEvidence(issue.issue_id);
    if (res.ok) {
      // TODO: 显示证据详情弹窗
      console.log('Evidence:', res);
    }
  } catch (e) {
    notifyError(e.message || '加载证据失败');
  }
}

// 重置
async function onReset() {
  if (!confirm('确定要重置所有采纳/忽略记录吗？')) return;
  try {
    const res = await essenceReset();
    if (res.ok) {
      notifySuccess('已重置');
      loadIssues();
    }
  } catch (e) {
    notifyError(e.message || '重置失败');
  }
}

// 计算步骤状态
const currentStep = computed(() => {
  if (adoptedCount.value > 0) return 3; // 已完成找方向
  if (issues.value.length > 0) return 2; // 进行中找方向
  return 1; // 等待找数据
});

// 获取步骤标签
function getStepLabel(step) {
  const labels = ['找数据', '找方向', '消灭问题'];
  return labels[step - 1] || '';
}

// 获取步骤状态类名
function getStepClass(step) {
  if (step < currentStep.value) return 'ai-step-done';
  if (step === currentStep.value) return 'ai-step-current';
  return 'ai-step-pending';
}
</script>

<template>
  <div class="ai-panel ai-panel-direction" data-panel="direction">
    <div class="ai-panel-header">
      <h4 class="ai-panel-title">找方向</h4>
      <div class="ai-panel-subtitle">识别经营问题，确定改进方向</div>
    </div>

    <div class="ai-panel-content">
      <!-- 步骤指示器 -->
      <div class="ai-stepper">
        <div v-for="n in 3" :key="n" :class="['ai-stepper-item', getStepClass(n)]">
          <div class="ai-stepper-icon">
            <span>{{ n }}</span>
            <i v-if="n < currentStep" class="ai-icon ai-icon-check"></i>
          </div>
          <div class="ai-stepper-label">{{ getStepLabel(n) }}</div>
        </div>
      </div>

      <!-- 摘要 -->
      <div v-if="issues.length > 0" class="ai-summary">
        <div class="ai-summary-item ai-summary-adopted">
          <div class="ai-summary-value">{{ adoptedCount }}</div>
          <div class="ai-summary-label">已采纳</div>
        </div>
        <div class="ai-summary-divider"></div>
        <div class="ai-summary-item ai-summary-ignored">
          <div class="ai-summary-value">{{ ignoredCount }}</div>
          <div class="ai-summary-label">已忽略</div>
        </div>
        <div class="ai-summary-divider"></div>
        <div class="ai-summary-item ai-summary-pending">
          <div class="ai-summary-value">{{ pendingCount }}</div>
          <div class="ai-summary-label">待处理</div>
        </div>
      </div>

      <!-- 数据不完整提示 -->
      <div v-if="dataIncompleteHint" class="ai-warning">
        <span class="ai-warning-icon">⚠️</span>
        <span class="ai-warning-text">数据未齐时结论仅供参考，请先补同步</span>
      </div>

      <!-- 问题列表 -->
      <div v-if="!loading && issues.length === 0" class="ai-empty">
        <div class="ai-empty-icon">🔍</div>
        <div class="ai-empty-text">暂无问题，请先完成「找数据」</div>
      </div>

      <div v-else-if="loading" class="ai-loading">
        <el-skeleton :rows="5" />
      </div>

      <div v-else class="ai-issues-list">
        <div
          v-for="issue in issues"
          :key="issue.issue_id"
          class="ai-issue-item"
        >
          <div class="ai-issue-header">
            <div class="ai-issue-title">{{ issue.title }}</div>
            <div class="ai-issue-category">{{ issue.category }}</div>
          </div>
          
          <div class="ai-issue-summary">
            {{ issue.summary }}
          </div>
          
          <div class="ai-issue-meta">
            <span class="ai-issue-urgency">
              <el-tag size="small" type="danger">
                紧急度 {{ issue.urgency }}
              </el-tag>
            </span>
            <span class="ai-issue-boss-hint">
              📝 {{ issue.boss_hint }}
            </span>
          </div>
          
          <div class="ai-issue-actions">
            <el-button
              v-if="issue.disposition !== 'adopt'"
              size="small"
              type="success"
              @click="onDisposition(issue, 'adopt')"
            >
              采纳
            </el-button>
            
            <el-button
              v-if="issue.disposition !== 'ignore'"
              size="small"
              @click="onDisposition(issue, 'ignore')"
            >
              忽略
            </el-button>
            
            <el-button
              v-if="issue.disposition === 'adopt'"
              size="small"
              type="success"
              disabled
            >
              ✅ 已采纳
            </el-button>
            
            <el-button
              v-if="issue.disposition === 'ignore'"
              size="small"
              disabled
            >
              ❌ 已忽略
            </el-button>
          </div>
        </div>
      </div>

      <!-- 下一步按钮 -->
      <div class="ai-panel-actions">
        <el-button
          type="primary"
          :disabled="!step3Unlocked"
          @click="onGoKill"
        >
          {{ step3Unlocked ? '下一步：消灭问题' : '请先至少采纳一条问题' }}
        </el-button>
        
        <el-button v-if="adoptedCount > 0 || ignoredCount > 0" @click="onReset">
          重置
        </el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ai-panel-direction {
  grid-column: 1 / -1;
}

.ai-stepper {
  display: flex;
  justify-content: space-between;
  margin-bottom: var(--zz-space-24);
  padding: 0 var(--zz-space-24);
}

.ai-stepper-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  position: relative;
}

.ai-stepper-icon {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--zz-bg-pending);
  border: 2px solid var(--zz-border);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--zz-fs-14);
  font-weight: 600;
  z-index: 1;
}

.ai-stepper-item.ai-step-done .ai-stepper-icon {
  background: var(--zz-success-bg);
  border-color: var(--zz-success-border);
  color: var(--zz-success-text);
}

.ai-stepper-item.ai-step-current .ai-stepper-icon {
  background: var(--zz-primary-bg);
  border-color: var(--zz-primary);
  color: var(--zz-primary-text);
}

.ai-stepper-label {
  margin-top: var(--zz-space-4);
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
}

.ai-stepper-item.ai-step-done .ai-stepper-label,
.ai-stepper-item.ai-step-current .ai-stepper-label {
  color: var(--zz-primary-text);
}

.ai-stepper-item:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 14px;
  right: -50%;
  width: 100%;
  height: 2px;
  background: var(--zz-border);
  z-index: 0;
}

.ai-stepper-item.ai-step-done::after {
  background: var(--zz-success-border);
}

.ai-stepper-item.ai-step-current::after {
  background: var(--zz-primary);
}

.ai-summary {
  display: flex;
  justify-content: center;
  gap: var(--zz-space-16);
  margin-bottom: var(--zz-space-16);
}

.ai-summary-item {
  text-align: center;
}

.ai-summary-value {
  font-size: var(--zz-fs-24);
  font-weight: 700;
}

.ai-summary-label {
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
}

.ai-summary-adopted .ai-summary-value { color: var(--zz-success-text); }
.ai-summary-ignored .ai-summary-value { color: var(--zz-danger); }
.ai-summary-pending .ai-summary-value { color: var(--zz-warning-text); }

.ai-summary-divider {
  width: 1px;
  height: 40px;
  background: var(--zz-border);
}

.ai-warning {
  display: flex;
  align-items: center;
  padding: var(--zz-space-8) var(--zz-space-12);
  background: var(--zz-bg-warning-subtle);
  border-radius: 6px;
  margin-bottom: var(--zz-space-16);
}

.ai-warning-icon {
  margin-right: var(--zz-space-8);
}

.ai-warning-text {
  font-size: var(--zz-fs-12);
  color: var(--zz-warning-text);
}

.ai-empty {
  text-align: center;
  padding: var(--zz-space-48);
}

.ai-empty-icon {
  font-size: var(--zz-fs-64);
  margin-bottom: var(--zz-space-16);
  color: var(--zz-text-secondary);
}

.ai-empty-text {
  color: var(--zz-text-secondary);
  font-size: var(--zz-fs-14);
}

.ai-loading {
  margin-top: var(--zz-space-16);
}

.ai-issues-list {
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-12);
  margin-top: var(--zz-space-16);
}

.ai-issue-item {
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 8px;
  padding: var(--zz-space-16);
}

.ai-issue-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: var(--zz-space-8);
}

.ai-issue-title {
  font-weight: 600;
  font-size: var(--zz-fs-14);
}

.ai-issue-category {
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
  text-transform: capitalize;
}

.ai-issue-summary {
  color: var(--zz-text-primary);
  font-size: var(--zz-fs-14);
  line-height: 1.6;
  margin-bottom: var(--zz-space-12);
}

.ai-issue-meta {
  display: flex;
  gap: var(--zz-space-12);
  margin-bottom: var(--zz-space-12);
}

.ai-issue-urgency {
  margin-right: auto;
}

.ai-issue-actions {
  display: flex;
  gap: var(--zz-space-8);
}

.ai-panel-actions {
  display: flex;
  gap: var(--zz-space-8);
  margin-top: var(--zz-space-16);
}
</style>
