<script setup>
// AI智管：AI经营指挥中心
// 包含 AI客户宝（默认首页）、编程中心、功能中心、智能体、任务中心
defineOptions({ name: 'AiSmartCenter' });
import { ref, computed } from 'vue';
import { useRouter, useRoute } from 'vue-router';
import { MagicStick, Monitor, User, Setting, Document } from '@element-plus/icons-vue';
import AiCustomerHome from './AiCustomerHome.vue';
import ProgrammingCenter from './ProgrammingCenter.vue';

const router = useRouter();
const route = useRoute();

const TABS = [
  { key: 'customer', label: 'AI客户宝', icon: Monitor, desc: '获客·销售·成交·利润' },
  { key: 'coding', label: '编程中心', icon: MagicStick, desc: '持续开发与优化' },
  { key: 'skills', label: '功能中心', icon: Document, desc: 'AI基础能力管理' },
  { key: 'agents', label: '智能体', icon: User, desc: 'AI员工管理' },
  { key: 'tasks', label: '任务中心', icon: Document, desc: '任务执行与监控' },
];

const activeTab = ref(route.query.tab || 'customer');

function switchTab(key) {
  activeTab.value = key;
  router.push({ query: { tab: key } });
}
</script>

<template>
  <div class="ai-smart-center">
    <!-- 顶部标题 -->
    <div class="ai-header">
      <h1>AI智管 · 经营指挥中心</h1>
      <p class="ai-subtitle">让AI主动获客、持续开发、促进成交、创造利润</p>
    </div>

    <!-- 二级选项卡 -->
    <el-tabs v-model="activeTab" class="ai-tabs" @tab-change="switchTab">
      <el-tab-pane
        v-for="tab in TABS"
        :key="tab.key"
        :name="tab.key"
        :label="tab.label"
        :class="{ 'ai-highlight': tab.key === 'customer' }"
      >
        <template #default>
          <div class="ai-tab-content">
            <div class="ai-tab-desc">{{ tab.desc }}</div>
            
            <!-- AI客户宝 -->
            <div v-if="activeTab === 'customer' || activeTab === ''">
              <AiCustomerHome />
            </div>
            
            <!-- 编程中心 -->
            <div v-if="activeTab === 'coding'">
              <ProgrammingCenter />
            </div>
            
            <!-- 功能中心（占位） -->
            <div v-if="activeTab === 'skills'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#409EFF"><Document /></el-icon>
                <p>功能中心开发中...</p>
              </div>
            </div>
            
            <!-- 智能体（占位） -->
            <div v-if="activeTab === 'agents'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#409EFF"><User /></el-icon>
                <p>智能体管理开发中...</p>
              </div>
            </div>
            
            <!-- 任务中心（占位） -->
            <div v-if="activeTab === 'tasks'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#409EFF"><Document /></el-icon>
                <p>任务中心开发中...</p>
              </div>
            </div>
          </div>
        </template>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<style scoped>
.ai-smart-center {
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

.ai-tabs {
  flex: 1;
  overflow: hidden;
}

.ai-tabs :deep(.el-tabs__header) {
  background: #f5f7fa;
}

.ai-tabs :deep(.el-tabs__item) {
  padding: 16px 24px;
}

.ai-highlight {
  background: linear-gradient(135deg, #3b82f6 0%, #60a5fa 100%) !important;
  color: white !important;
}

.ai-tab-content {
  height: 100%;
  overflow-y: auto;
  padding: 20px;
}

.ai-tab-desc {
  font-size: 14px;
  color: #606266;
  margin-bottom: 20px;
}

.ai-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 300px;
  color: #909399;
}
</style>
