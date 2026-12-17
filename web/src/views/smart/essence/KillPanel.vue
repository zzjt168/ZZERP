<script setup>
// AI 优化闭环 · 消灭问题
// 显示执行计划，支持批准/驳回/结案
import { ref, computed, onMounted } from 'vue';
import {
  essenceGetPlan,
  essenceApprovePlan,
  essenceRejectPlan,
  essenceResolvePlan,
  essenceReset,
  essenceFindData,
  essenceGetLoopStatus
} from '@/api/smart';
import { notifySuccess, notifyError } from '@/utils/notify';

const emit = defineEmits(['go-back']);

const plan = ref(null);
const loading = ref(false);
const unlocked = ref(false);
const readonlyBeforeApprove = ref(false);
const note = ref('');

// 加载计划
async function loadPlan() {
  loading.value = true;
  try {
    const res = await essenceGetPlan();
    if (res.ok) {
      plan.value = res.plan || null;
      unlocked.value = res.step3_unlocked || false;
      readonlyBeforeApprove.value = res.readonly_before_approve || false;
    } else {
      note.value = res.error || '请先完成「找方向」';
    }
  } catch (e) {
    notifyError(e.message || '加载计划失败');
    note.value = e.message || '加载计划失败';
  } finally {
    loading.value = false;
  }
}

// 批准计划
async function onApprove() {
  try {
    const res = await essenceApprovePlan();
    if (res.ok) {
      notifySuccess('已批准执行');
      loadPlan();
    }
  } catch (e) {
    notifyError(e.message || '批准失败');
  }
}

// 驳回计划
async function onReject() {
  if (!confirm('确定要驳回计划吗？')) return;
  try {
    const res = await essenceRejectPlan();
    if (res.ok) {
      notifySuccess('已驳回');
      loadPlan();
    }
  } catch (e) {
    notifyError(e.message || '驳回失败');
  }
}

// 结案
async function onResolve() {
  if (!confirm('确定要结案吗？')) return;
  try {
    const res = await essenceResolvePlan();
    if (res.ok) {
      notifySuccess('已结案');
      loadPlan();
    }
  } catch (e) {
    notifyError(e.message || '结案失败');
  }
}

// 重置
async function onReset() {
  if (!confirm('确定要重置所有计划吗？')) return;
  try {
    const res = await essenceReset();
    if (res.ok) {
      notifySuccess('已重置');
      loadPlan();
    }
  } catch (e) {
    notifyError(e.message || '重置失败');
  }
}

// 返回上一步
function onGoBack() {
  emit('go-back');
}

// 计算步骤状态
const currentStep = computed(() => {
  if (!plan.value) return 3; // 未解锁
  if (plan.value.status === 'resolved' || plan.value.status === 'landed') return 4; // 已结案
  if (plan.value.status === 'executing' || plan.value.status === 'in_progress' || plan.value.status === 'pending_confirm') return 3; // 执行中
  if (plan.value.status === 'draft') return 2; // 等待批准
  return 1; // 创建中
});

// 获取步骤标签
function getStepLabel(step) {
  const labels = ['找数据', '找方向', '消灭问题', '结案'];
  return labels[step - 1] || '';
}

// 获取步骤状态类名
function getStepClass(step) {
  if (step < currentStep.value) return 'ai-step-done';
  if (step === currentStep.value) return 'ai-step-current';
  return 'ai-step-pending';
}

// 获取计划状态标签
function getPlanStatusLabel() {
  if (!plan.value) return '未创建';
  const label = plan.value.status_label || plan.value.status || '未知状态';
  return label;
}

// 获取计划状态颜色
function getPlanStatusColor() {
  const status = plan.value?.status;
  if (status === 'resolved' || status === 'landed') return 'success';
  if (status === 'executing' || status === 'in_progress') return 'primary';
  if (status === 'draft' || status === 'pending_confirm') return 'warning';
  return 'info';
}
</script>

<template>
  <div class="ai-panel ai-panel-kill" data-panel="kill">
    <div class="ai-panel-header">
      <h4 class="ai-panel-title">消灭问题</h4>
      <div class="ai-panel-subtitle">执行整改计划，落实优化措施</div>
    </div>

    <div class="ai-panel-content">
      <!-- 步骤指示器 -->
      <div class="ai-stepper">
        <div v-for="n in 4" :key="n" :class="['ai-stepper-item', getStepClass(n)]">
          <div class="ai-stepper-icon">
            <span>{{ n }}</span>
            <i v-if="n < currentStep" class="ai-icon ai-icon-check"></i>
          </div>
          <div class="ai-stepper-label">{{ getStepLabel(n) }}</div>
        </div>
      </div>

      <!-- 未解锁提示 -->
      <div v-if="!unlocked" class="ai-unlocked">
        <div class="ai-unlocked-icon">🔒</div>
        <div class="ai-unlocked-text">{{ note || '请先在「找方向」里点采纳，再来消灭问题' }}</div>
        <el-button type="primary" size="small" @click="onGoBack">
          返回找方向
        </el-button>
      </div>

      <!-- 加载中 -->
      <div v-else-if="loading" class="ai-loading">
        <el-skeleton :rows="5" />
      </div>

      <!-- 无计划 -->
      <div v-else-if="!plan" class="ai-empty">
        <div class="ai-empty-icon">📋</div>
        <div class="ai-empty-text">暂无计划，请先完成「找方向」</div>
      </div>

      <!-- 计划详情 -->
      <div v-else class="ai-plan">
        <!-- 计划摘要 -->
        <div class="ai-plan-header">
          <div class="ai-plan-id">{{ plan.plan_id }}</div>
          <el-tag
            size="small"
            :type="getPlanStatusColor()"
          >
            {{ getPlanStatusLabel() }}
          </el-tag>
        </div>

        <!-- 问题列表 -->
        <div class="ai-issues">
          <div
            v-for="issue in plan.issues"
            :key="issue.issue_id"
            class="ai-issue"
          >
            <div class="ai-issue-title">
              <span class="ai-issue-emoji">🎯</span>
              <span>{{ issue.title }}</span>
            </div>
            <div class="ai-issue-category">{{ issue.category }}</div>
          </div>
        </div>

        <!-- 执行步骤 -->
        <div v-if="plan.steps && plan.steps.length > 0" class="ai-steps">
          <div
            v-for="step in plan.steps"
            :key="step.step_id"
            class="ai-step"
            :class="`ai-step-${step.status}`"
          >
            <div class="ai-step-icon">
              <span>{{ step.seq }}</span>
            </div>
            <div class="ai-step-content">
              <div class="ai-step-title">{{ step.title }}</div>
              <div class="ai-step-owner">负责人：{{ step.owner }}</div>
              <div class="ai-step-done-when">完成条件：{{ step.done_when }}</div>
            </div>
            <div class="ai-step-status">
              <el-tag size="small" :type="{
                done: 'success',
                running: 'primary',
                pending: 'info',
                cancelled: 'info',
              }[step.status] || 'info'">
                {{ {
                  done: '已完成',
                  running: '进行中',
                  pending: '待开始',
                  cancelled: '已取消',
                }[step.status] || step.status }}
              </el-tag>
            </div>
          </div>
        </div>

        <!-- 操作按钮 -->
        <div class="ai-plan-actions">
          <!-- 草稿状态 -->
          <div v-if="plan.status === 'draft'" class="ai-actions-draft">
            <el-button type="primary" @click="onApprove">
              批准执行
            </el-button>
            <el-button @click="onReject">
              驳回
            </el-button>
            <el-button v-if="plan.created_at" @click="onReset">
              重置
            </el-button>
          </div>

          <!-- 执行中/进行中/待人确认 -->
          <div v-if="['executing', 'in_progress', 'pending_confirm'].includes(plan.status)" class="ai-actions-executing">
            <el-button type="success" @click="onResolve">
              人确认结案
            </el-button>
            <el-button @click="onReject">
              驳回
            </el-button>
          </div>

          <!-- 已结案/已落地 -->
          <div v-if="plan.status === 'resolved' || plan.status === 'landed'" class="ai-actions-resolved">
            <div class="ai-resolved-hint">
              <span class="ai-resolved-icon">✅</span>
              <span>已结案</span>
            </div>
            <el-button @click="onReset">
              重置
            </el-button>
          </div>
        </div>
      </div>

      <!-- 底部提示 -->
      <div v-if="plan && note" class="ai-panel-note">
        <span>{{ note }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ai-panel-kill {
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

.ai-unlocked {
  text-align: center;
  padding: var(--zz-space-48);
}

.ai-unlocked-icon {
  font-size: var(--zz-fs-64);
  margin-bottom: var(--zz-space-16);
  color: var(--zz-warning-text);
}

.ai-unlocked-text {
  color: var(--zz-text-secondary);
  font-size: var(--zz-fs-14);
  margin-bottom: var(--zz-space-16);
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

.ai-plan {
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 8px;
  padding: var(--zz-space-16);
  margin-top: var(--zz-space-16);
}

.ai-plan-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: var(--zz-space-16);
}

.ai-plan-id {
  font-size: var(--zz-fs-14);
  color: var(--zz-text-secondary);
}

.ai-issues {
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-8);
  margin-bottom: var(--zz-space-16);
}

.ai-issue {
  display: flex;
  align-items: center;
  padding: var(--zz-space-8) var(--zz-space-12);
  background: var(--zz-bg-pending);
  border-radius: 6px;
}

.ai-issue-title {
  display: flex;
  align-items: center;
  font-weight: 500;
  font-size: var(--zz-fs-14);
}

.ai-issue-emoji {
  margin-right: var(--zz-space-8);
}

.ai-issue-category {
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
  margin-left: auto;
}

.ai-steps {
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-12);
  margin-bottom: var(--zz-space-16);
}

.ai-step {
  display: flex;
  gap: var(--zz-space-12);
  padding: var(--zz-space-12);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 6px;
}

.ai-step-icon {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--zz-bg-pending);
  border: 2px solid var(--zz-border);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.ai-step-content {
  flex: 1;
}

.ai-step-title {
  font-weight: 500;
  font-size: var(--zz-fs-14);
  margin-bottom: var(--zz-space-4);
}

.ai-step-owner,
.ai-step-done-when {
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
}

.ai-step-status {
  display: flex;
  align-items: center;
}

.ai-step-status .ai-icon {
  font-size: var(--zz-fs-14);
  margin-left: var(--zz-space-8);
}

.ai-step.done .ai-step-icon {
  background: var(--zz-success-bg);
  border-color: var(--zz-success-border);
  color: var(--zz-success-text);
}

.ai-step.running .ai-step-icon {
  background: var(--zz-primary-bg);
  border-color: var(--zz-primary);
  color: var(--zz-primary-text);
}

.ai-panel-actions {
  display: flex;
  gap: var(--zz-space-8);
  margin-top: var(--zz-space-16);
}

.ai-actions-draft,
.ai-actions-executing,
.ai-actions-resolved {
  display: flex;
  gap: var(--zz-space-8);
}

.ai-resolved-hint {
  display: flex;
  align-items: center;
  font-size: var(--zz-fs-14);
  color: var(--zz-success-text);
}

.ai-resolved-icon {
  margin-right: var(--zz-space-4);
}

.ai-panel-note {
  margin-top: var(--zz-space-16);
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
}
</style>
