<script setup>
// AI智管：AI经营指挥中心 - 聚焦AI辅助销售成交
// 核心功能：AI客户宝（获客·销售·成交·利润）
// 支撑功能：AI销售分析、AI销售策略、AI辅助录单
// 管理工具：AI组织中枢、人效薪酬
// 系统功能：待办、汇报、风控、消息等
defineOptions({ name: 'AiSmartCenter' });
import { ref, computed } from 'vue';
import { useRouter, useRoute } from 'vue-router';
import { Monitor, Money, Setting, Document, Warning, Share, BugReport } from '@element-plus/icons-vue';
import AiCustomerHome from './AiCustomerHome.vue';
import ProgrammingCenter from './AIGroup/AIProgrammingCenter.vue';
import AbsorbGjp from './AbsorbGjp.vue';
import EssenceRouter from './smart/essence/EssenceRouter.vue';

const router = useRouter();
const route = useRoute();

const TABS = [
  // AI销售主线（核心功能）
  { key: 'customer', label: 'AI客户宝', icon: Monitor, desc: '获客·销售·成交·利润', priority: 1 },
  { key: 'advisor', label: '经营参谋', icon: Warning, desc: 'AI分析·问题诊断·方向指引', priority: 2 },
  { key: 'sales', label: '销售作战', icon: Share, desc: '策略·渠道·目标管理', priority: 3 },
  { key: 'ai_order', label: 'AI助手录单', icon: Document, desc: '智能填单·历史参考·快速录入', priority: 4 },
  { key: 'todo', label: '我的待办', icon: Document, desc: '审批·待办·提醒', priority: 5 },
  { key: 'report', label: '工作汇报', icon: Document, desc: '日报·周报·月报', priority: 6 },
  { key: 'cash', label: '资金风控', icon: Document, desc: '风险·预警·控制', priority: 7 },
  { key: 'payroll', label: '人效薪酬', icon: Document, desc: '绩效·薪酬·激励', priority: 8 },
  
  // 重要支撑
  { key: 'fund_turn', label: '资金周转', icon: Document, desc: '资金计划·周转管理', priority: 9 },
  { key: 'absorb_gjp', label: '吸收管家婆', icon: Document, desc: '数据迁移·系统对接', priority: 10 },
  { key: 'essence', label: 'AI优化闭环', icon: BugReport, desc: '找数据·找方向·消灭问题', priority: 10.5 },
  
  // 管理工具
  { key: 'center', label: 'AI组织中枢', icon: Monitor, desc: '团队管理·绩效激励', priority: 11 },
  { key: 'command', label: '司令台', icon: Document, desc: '指挥调度·数据监控', priority: 12 },
  { key: 'org', label: '组织人才', icon: Document, desc: '组织架构·人才管理', priority: 13 },
  { key: 'message', label: '消息中心', icon: Document, desc: '系统消息·通知提醒', priority: 14 },
  
  // 系统功能
  { key: 'program', label: '编程中心', icon: Setting, desc: '开发·调试·部署', priority: 15 },
  { key: 'help', label: '帮助', icon: Setting, desc: '帮助文档·使用指南', priority: 16 },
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
      <h1>AI智管 · AI辅助销售成交</h1>
      <p class="ai-subtitle">AI客户宝 · 经营参谋 · 销售作战 · 助手录单 · 待办汇报 · 风控薪酬 · 资金周转 · 吸收管家婆 · 组织人才 · 消息中心</p>
    </div>

    <!-- 二级选项卡 -->
    <el-tabs v-model="activeTab" class="ai-tabs" @tab-change="switchTab">
      <el-tab-pane
        v-for="tab in TABS" :key="tab.key"
        :name="tab.key"
        :label="tab.label"
        :class="{ 'ai-highlight': tab.key === 'customer' }"
      >
        <template #default>
          <div class="ai-tab-content">
            <div class="ai-tab-desc">{{ tab.desc }}</div>
            
            <!-- AI客户宝 -->
            <div v-if="tab.key === 'customer'">
              <AiCustomerHome />
            </div>
            
            <!-- 经营参谋（占位） -->
            <div v-if="tab.key === 'advisor'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#e6a23c"><Warning /></el-icon>
                <p>经营参谋开发中...</p>
                <p class="ai-sub-desc">AI分析问题 · 诊断经营 · 给出方向</p>
              </div>
            </div>
            
            <!-- 销售作战（占位） -->
            <div v-if="tab.key === 'sales'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#67c23a"><Money /></el-icon>
                <p>销售作战开发中...</p>
                <p class="ai-sub-desc">销售策略 · 渠道管理 · 目标跟踪</p>
              </div>
            </div>
            
            <!-- AI助手录单（占位） -->
            <div v-if="tab.key === 'ai_order'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#409eff"><Document /></el-icon>
                <p>AI助手录单开发中...</p>
                <p class="ai-sub-desc">智能填单 · 历史参考 · 快速录入</p>
              </div>
            </div>
            
            <!-- 我的待办（占位） -->
            <div v-if="tab.key === 'todo'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#909399"><Document /></el-icon>
                <p>我的待办开发中...</p>
                <p class="ai-sub-desc">审批待办 · 事项提醒 · 消息通知</p>
              </div>
            </div>
            
            <!-- 工作汇报（占位） -->
            <div v-if="tab.key === 'report'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#909399"><Document /></el-icon>
                <p>工作汇报开发中...</p>
                <p class="ai-sub-desc">日报周报月报 · 数据分析 · 总结报告</p>
              </div>
            </div>
            
            <!-- 资金风控（占位） -->
            <div v-if="tab.key === 'cash'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#f56c6c"><Document /></el-icon>
                <p>资金风控开发中...</p>
                <p class="ai-sub-desc">风险预警 · 资金控制 · 账期管理</p>
              </div>
            </div>
            
            <!-- 人效薪酬（占位） -->
            <div v-if="tab.key === 'payroll'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#909399"><Document /></el-icon>
                <p>人效薪酬开发中...</p>
                <p class="ai-sub-desc">绩效管理 · 薪酬计算 · 激励方案</p>
              </div>
            </div>
            
            <!-- 资金周转（占位） -->
            <div v-if="tab.key === 'fund_turn'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#409eff"><Document /></el-icon>
                <p>资金周转开发中...</p>
                <p class="ai-sub-desc">资金计划 · 周转管理 · 现金流预测</p>
              </div>
            </div>
            
            <!-- 吸收管家婆 -->
            <div v-if="tab.key === 'absorb_gjp'">
              <AbsorbGjp />
            </div>
            
            <!-- AI组织中枢（占位） -->
            <div v-if="tab.key === 'center'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#909399"><Monitor /></el-icon>
                <p>AI组织中枢开发中...</p>
                <p class="ai-sub-desc">团队管理 · 绩效激励 · 任务分配</p>
              </div>
            </div>
            
            <!-- 司令台（占位） -->
            <div v-if="tab.key === 'command'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#909399"><Document /></el-icon>
                <p>司令台开发中...</p>
                <p class="ai-sub-desc">指挥调度 · 数据监控 · 决策支持</p>
              </div>
            </div>
            
            <!-- 组织人才（占位） -->
            <div v-if="tab.key === 'org'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#909399"><Document /></el-icon>
                <p>组织人才开发中...</p>
                <p class="ai-sub-desc">组织架构 · 人才管理 · 招聘配置</p>
              </div>
            </div>
            
            <!-- 消息中心（占位） -->
            <div v-if="tab.key === 'message'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#909399"><Document /></el-icon>
                <p>消息中心开发中...</p>
                <p class="ai-sub-desc">系统消息 · 通知公告 · 提醒推送</p>
              </div>
            </div>
            
            <!-- 编程中心 -->
            <div v-if="tab.key === 'program'">
              <ProgrammingCenter />
            </div>
            
            <!-- 帮助（占位） -->
            <div v-if="tab.key === 'help'">
              <div class="ai-placeholder">
                <el-icon :size="64" color="#909399"><Setting /></el-icon>
                <p>帮助开发中...</p>
                <p class="ai-sub-desc">帮助文档 · 使用指南 · 视频教程</p>
              </div>
            </div>
            
            <!-- AI 优化闭环三步走 -->
            <div v-if="tab.key === 'essence'">
              <EssenceRouter />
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
