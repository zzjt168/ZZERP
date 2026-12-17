<script setup>
// AI 优化闭环三步走路由
// 根据 URL 参数显示对应的步骤组件
defineOptions({ name: 'EssenceRouter' });
import { ref, computed, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import FindPanel from './FindPanel.vue';
import DirectionPanel from './DirectionPanel.vue';
import KillPanel from './KillPanel.vue';

const route = useRoute();
const router = useRouter();

const currentStep = computed(() => {
  const step = route.query.step || 'find';
  return step;
});

// 步骤名称映射
const stepNames = {
  find: '第一步：找数据',
  direction: '第二步：找方向',
  kill: '第三步：消灭问题',
};

// 路径映射
const stepPaths = {
  find: '/ai/smart/essence?step=find',
  direction: '/ai/smart/essence?step=direction',
  kill: '/ai/smart/essence?step=kill',
};

// 返回上一步
function goBack() {
  if (currentStep.value === 'kill') {
    router.push(stepPaths.direction);
  } else if (currentStep.value === 'direction') {
    router.push(stepPaths.find);
  }
}

// 是否显示返回按钮
const showBackButton = computed(() => {
  return currentStep.value !== 'find';
});
</script>

<template>
  <div class="essence-router">
    <!-- 顶部导航 -->
    <div class="router-header">
      <h2>AI 优化闭环三步走</h2>
      <div class="steps-nav">
        <div :class="['step-item', { active: currentStep === 'find' }]">
          <div class="step-icon"><el-icon><Monitor /></el-icon></div>
          <div class="step-label">找数据</div>
        </div>
        <div class="step-separator"><el-icon><ArrowRight /></el-icon></div>
        <div :class="['step-item', { active: currentStep === 'direction' }]">
          <div class="step-icon"><el-icon><Warning /></el-icon></div>
          <div class="step-label">找方向</div>
        </div>
        <div class="step-separator"><el-icon><ArrowRight /></el-icon></div>
        <div :class="['step-item', { active: currentStep === 'kill' }]">
          <div class="step-icon"><el-icon><BugReport /></el-icon></div>
          <div class="step-label">消灭问题</div>
        </div>
      </div>
    </div>

    <!-- 返回按钮 -->
    <div class="back-button" v-if="showBackButton">
      <el-button @click="goBack">
        <el-icon><ArrowLeft /></el-icon> 返回 {{ stepNames[getPrevStep()] }}
      </el-button>
    </div>

    <!-- 步骤内容 -->
    <div class="step-content">
      <keep-alive>
        <component :is="currentStep === 'find' ? 'FindPanel' : currentStep === 'direction' ? 'DirectionPanel' : 'KillPanel'" />
      </keep-alive>
    </div>
  </div>
</template>

<style scoped>
.essence-router {
  padding: 20px;
  max-width: 1200px;
  margin: 0 auto;
}

.router-header {
  margin-bottom: 32px;
}

.router-header h2 {
  margin: 0 0 16px 0;
  font-size: 24px;
  color: #303133;
}

.steps-nav {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
}

.step-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 16px 32px;
  border-radius: 8px;
  background: #f5f7fa;
  transition: all 0.3s;
  cursor: pointer;
}

.step-item:hover {
  background: #ecf5ff;
}

.step-item.active {
  background: #ecf5ff;
  border: 2px solid #409eff;
}

.step-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: #fff;
  color: #909399;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
}

.step-item.active .step-icon {
  background: #ecf5ff;
  color: #409eff;
}

.step-label {
  font-size: 14px;
  color: #606266;
  font-weight: 500;
}

.step-item.active .step-label {
  color: #409eff;
}

.step-separator {
  color: #c0c4cc;
}

.back-button {
  margin-bottom: 24px;
}

.step-content {
  background: white;
  border-radius: 8px;
  padding: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}
</style>
