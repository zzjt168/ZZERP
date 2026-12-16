<template>
  <div class="ai-ragflow-center">
    <!-- RAGFlow 知识中心 -->
    <div class="ai-header">
      <h1>RAGFlow 知识中心</h1>
      <p class="ai-subtitle">企业知识库 · 产品知识库 · 技术图纸库 · 销售知识库 · 行业知识库</p>
    </div>
    
    <div class="ai-content">
      <div class="ai-placeholder">
        <el-icon :size="80" color="#e6a23c"><Document /></el-icon>
        <h2>RAGFlow 知识中心开发中...</h2>
        <p class="ai-sub-desc">
          核心功能：<br>
          • 企业知识库：公司制度 · 流程规范 · 组织架构<br>
          • 产品知识库：产品参数 · 技术规格 · 使用说明<br>
          • 技术图纸库：设计图纸 · 工艺文件 · BOM表<br>
          • 销售知识库：销售话术 · 案例分享 · 竞品分析<br>
          • 行业知识库：市场动态 · 竞争对手 · 行业趋势
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AIRAGFlowCenter' });
import { Document } from '@element-plus/icons-vue';
</script>

<style scoped>
.ai-ragflow-center {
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
