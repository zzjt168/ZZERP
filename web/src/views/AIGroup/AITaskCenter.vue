<template>
  <div class="ai-task-center">
    <!-- 任务中心 - 任务执行体系 -->
    <div class="ai-header">
      <h1>任务中心 · 任务执行体系</h1>
      <p class="ai-subtitle">我的待办 · AI执行任务 · 定时任务 · 工作汇报</p>
    </div>
    
    <div class="ai-content">
      <div class="ai-placeholder">
        <el-icon :size="80" color="#e6a23c"><Bell /></el-icon>
        <h2>任务中心开发中...</h2>
        <p class="ai-sub-desc">
          核心功能：<br>
          • 我的待办：审批待办 · 事项提醒<br>
          • AI执行任务：任务分配 · 执行跟踪<br>
          • 定时任务：周期任务 · 自动执行<br>
          • 工作汇报：日报 · 周报 · 月报<br>
          • 任务验收：任务完成 · 质量检查<br>
          • 消息中心：系统消息 · 通知提醒
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AITaskCenter' });
import { Bell } from '@element-plus/icons-vue';
</script>

<style scoped>
.ai-task-center {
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
