<template>
  <div class="ai-programming-center">
    <!-- Coder 编程中心 -->
    <div class="ai-header">
      <h1>Coder 编程中心</h1>
      <p class="ai-subtitle">OpenCode · Codex · GitHub仓库 · 开发任务 · 测试部署 · 吸收管家婆</p>
    </div>
    
    <div class="ai-content">
      <ProgrammingCenter />
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AIProgrammingCenter' });
import ProgrammingCenter from '../ProgrammingCenter.vue';
</script>

<style scoped>
.ai-programming-center {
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
</style>
