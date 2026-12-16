<template>
  <div class="ai-freefall-center">
    <!-- Freefall 电脑操作中心 -->
    <div class="ai-header">
      <h1>Freefall 电脑操作中心</h1>
      <p class="ai-subtitle">Mac电脑管理 · Windows电脑管理 · 浏览器操作 · 软件操作</p>
    </div>
    
    <div class="ai-content">
      <div class="ai-placeholder">
        <el-icon :size="80" color="#67c23a"><Monitor /></el-icon>
        <h2>Freefall 电脑操作中心开发中...</h2>
        <p class="ai-sub-desc">
          核心功能：<br>
          • Mac电脑管理：远程控制 · 文件操作 · 命令执行<br>
          • Windows电脑管理：远程控制 · 文件操作 · 命令执行<br>
          • 浏览器操作：自动登录 · 数据抓取 · 表单填写<br>
          • 软件操作：ERP操作 · 财务软件 · 办公软件<br>
          • 执行记录：操作日志 · 屏幕录制 · 执行回放
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AIFreefallCenter' });
import { Monitor } from '@element-plus/icons-vue';
</script>

<style scoped>
.ai-freefall-center {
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
