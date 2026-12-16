<template>
  <div class="ai-agents-center">
    <!-- Agents 智能体中心 -->
    <div class="ai-header">
      <h1>Agents 智能体中心</h1>
      <p class="ai-subtitle">AI销售员 · AI采购员 · AI跟单员 · AI运营员 · AI财务员</p>
    </div>
    
    <div class="ai-content">
      <div class="ai-placeholder">
        <el-icon :size="80" color="#409eff"><Monitor /></el-icon>
        <h2>Agents 智能体中心开发中...</h2>
        <p class="ai-sub-desc">
          核心功能：<br>
          • AI销售员：获客 · 销售 · 成交<br>
          • AI采购员：采购 · 供应商管理<br>
          • AI跟单员：订单跟踪 · 客户沟通<br>
          • AI运营员：数据分析 · 策略优化<br>
          • AI财务员：账务处理 · 财务分析<br>
          • AI员工管理：权限 · 角色 · 协作
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AIAgentsCenter' });
import { Monitor } from '@element-plus/icons-vue';
</script>

<style scoped>
.ai-agents-center {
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
