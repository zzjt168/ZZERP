<template>
  <div class="ai-system-monitor">
    <!-- 系统运行监控 -->
    <div class="ai-header">
      <h1>系统运行监控</h1>
      <p class="ai-subtitle">服务运行状态 · ERP数据连接 · MCP工具管理 · 外部系统连接 · 安全权限管理 · 异常报警 · 操作日志 · 帮助中心</p>
    </div>
    
    <div class="ai-content">
      <div class="ai-placeholder">
        <el-icon :size="80" color="#f56c6c"><Monitor /></el-icon>
        <h2>系统运行监控开发中...</h2>
        <p class="ai-sub-desc">
          核心功能：<br>
          • 服务运行状态：服务器状态 · 进程监控 · 性能指标<br>
          • ERP数据连接：数据库连接 · 数据同步 · 数据一致性<br>
          • MCP工具管理：MCP工具注册 · 工具调用 · 工具监控<br>
          • 外部系统连接：第三方系统对接 · API管理 · 数据集成<br>
          • 安全权限管理：用户权限 · 数据安全 · 操作审计<br>
          • 异常报警：错误日志 · 异常检测 · 告警通知<br>
          • 操作日志：用户操作 · 系统操作 · 日志查询<br>
          • 帮助中心：使用文档 · 常见问题 · 在线帮助
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AISystemMonitor' });
import { Monitor } from '@element-plus/icons-vue';
</script>

<style scoped>
.ai-system-monitor {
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
