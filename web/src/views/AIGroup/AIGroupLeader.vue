<template>
  <div class="ai-group-leader">
    <!-- AI总管 - 核心指挥中枢 -->
    <div class="ai-header">
      <h1>AI总管 · 企业指挥中枢</h1>
      <p class="ai-subtitle">统一任务入口 · 经营决策 · 指挥调度</p>
    </div>
    
    <div class="ai-content">
      <div class="ai-placeholder">
        <el-icon :size="80" color="#e6a23c"><Monitor /></el-icon>
        <h2>AI总管开发中...</h2>
        <p class="ai-sub-desc">
          核心功能：<br>
          • 对话交互：自然语言下达任务<br>
          • 经营参谋：数据分析与决策<br>
          • 司令台：指挥调度与监控<br>
          • AI组织中枢：团队管理与协调<br>
          • 经营目标：目标设定与跟踪<br>
          • 决策审批：高风险操作审批
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AIGroupLeader' });
import { Monitor } from '@element-plus/icons-vue';
</script>

<style scoped>
.ai-group-leader {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.ai-header {
  padding: 20px;
  text-align: center;
  background: linear-gradient(135deg, #1e3a8a 0%, #1e40af 100%);
  color: white;
}

.ai-header h1 {
  margin: 0 0 8px 0;
  font-size: 24px;
  font-weight: bold;
}

.ai-subtitle {
  margin: 0;
  font-size: 14px;
  opacity: 0.9;
}

.ai-content {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
}

.ai-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 400px;
  color: #909399;
}

.ai-sub-desc {
  font-size: 14px;
  color: #606266;
  line-height: 1.6;
}
</style>
