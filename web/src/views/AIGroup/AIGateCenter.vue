<template>
  <div class="ai-gate-center">
    <!-- Gate 模型网关 -->
    <div class="ai-header">
      <h1>Gate 模型网关</h1>
      <p class="ai-subtitle">云端模型 · 本地模型 · API管理 · 模型智能调度 · AI费用控制</p>
    </div>
    
    <div class="ai-content">
      <div class="ai-placeholder">
        <el-icon :size="80" color="#e6a23c"><Monitor /></el-icon>
        <h2>Gate 模型网关开发中...</h2>
        <p class="ai-sub-desc">
          核心功能：<br>
          • 云端模型：OpenAI · Claude · Gemini · 其他云端模型<br>
          • 本地模型：本地部署的AI模型 · GGUF量化模型<br>
          • API管理：API密钥管理 · 请求限流 · 错误处理<br>
          • 模型智能调度：根据任务自动选择模型 · 模型负载均衡<br>
          • AI费用控制：预算管理 · 成本监控 · 费用预警
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AIGateCenter' });
import { Monitor } from '@element-plus/icons-vue';
</script>

<style scoped>
.ai-gate-center {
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
