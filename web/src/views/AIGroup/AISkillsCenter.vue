<template>
  <div class="ai-skills-center">
    <!-- Skills 技能中心 -->
    <div class="ai-header">
      <h1>Skills 技能中心</h1>
      <p class="ai-subtitle">获客技能 · 销售技能 · 报价技能 · 跟单技能 · 办公技能</p>
    </div>
    
    <div class="ai-content">
      <div class="ai-placeholder">
        <el-icon :size="80" color="#67c23a"><User /></el-icon>
        <h2>Skills 技能中心开发中...</h2>
        <p class="ai-sub-desc">
          核心功能：<br>
          • 获客技能：线索获取 · 客户筛选 · 初次接触<br>
          • 销售技能：需求分析 · 方案推荐 · 谈判技巧<br>
          • 报价技能：成本计算 · 报价策略 · 报价单生成<br>
          • 跟单技能：订单跟踪 · 客户沟通 · 问题处理<br>
          • 办公技能：文档处理 · 数据分析 · 沟通协作
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AISkillsCenter' });
import { User } from '@element-plus/icons-vue';
</script>

<style scoped>
.ai-skills-center {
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
