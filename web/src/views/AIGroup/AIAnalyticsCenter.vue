<template>
  <div class="ai-analytics-center">
    <!-- 数据分析中心 -->
    <div class="ai-header">
      <h1>数据分析中心</h1>
      <p class="ai-subtitle">销售分析 · 利润分析 · 资金风控 · 资金周转 · 人效薪酬 · 经营问题诊断</p>
    </div>
    
    <div class="ai-content">
      <div class="ai-placeholder">
        <el-icon :size="80" color="#409eff"><DataAnalysis /></el-icon>
        <h2>数据分析中心开发中...</h2>
        <p class="ai-sub-desc">
          核心功能：<br>
          • 销售分析：销售趋势 · 客户分析 · 产品分析 · 渠道分析<br>
          • 利润分析：利润构成 · 毛利率 · 净利润率 · 利润预测<br>
          • 资金风控：应收账款 · 账期管理 · 风险预警<br>
          • 资金周转：现金流 · 周转率 · 资金计划<br>
          • 人效薪酬：人效分析 · 薪酬结构 · 绩效考核<br>
          • 经营问题诊断：问题识别 · 根因分析 · 解决方案
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AIAnalyticsCenter' });
import { DataAnalysis } from '@element-plus/icons-vue';
</script>

<style scoped>
.ai-analytics-center {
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
