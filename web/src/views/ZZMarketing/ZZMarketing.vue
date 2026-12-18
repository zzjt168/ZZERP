<template>
  <div class="zz-marketing">
    <!-- 顶部导航 -->
    <div class="marketing-header">
      <h1>ZZMarketing 营销网关</h1>
      <div class="header-actions">
        <el-button type="primary" @click="handleNewCampaign">
          <el-icon><Plus /></el-icon>
          新建营销活动
        </el-button>
      </div>
    </div>

    <!-- 核心经营指标 -->
    <div class="marketing-metrics">
      <el-row :gutter="20">
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><Monitor /></el-icon></div>
            <div class="metric-value">{{ metrics.activeCustomers }}</div>
            <div class="metric-label">今日新增客户</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card highlight">
            <div class="metric-icon"><el-icon><User /></el-icon></div>
            <div class="metric-value">{{ metrics.inquiries }}</div>
            <div class="metric-label">今日有效询盘</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card success">
            <div class="metric-icon"><el-icon><Money /></el-icon></div>
            <div class="metric-value">¥{{ (metrics.quoteAmount / 10000).toFixed(2) }}万</div>
            <div class="metric-label">今日报价金额</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card success">
            <div class="metric-icon"><el-icon><Box /></el-icon></div>
            <div class="metric-value">¥{{ (metrics.profit / 10000).toFixed(2) }}万</div>
            <div class="metric-label">AI贡献毛利</div>
          </div>
        </el-col>
      </el-row>

      <el-row :gutter="20" style="margin-top: 20px">
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><Setting /></el-icon></div>
            <div class="metric-value">¥{{ (metrics.runningCost / 10000).toFixed(2) }}万</div>
            <div class="metric-label">AI运行成本</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card highlight">
            <div class="metric-icon"><el-icon><Monitor /></el-icon></div>
            <div class="metric-value">{{ metrics.roi.toFixed(1) }}x</div>
            <div class="metric-label">AI自我造血率</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card success">
            <div class="metric-icon"><el-icon><UserFilled /></el-icon></div>
            <div class="metric-value">{{ metrics.pendingFollowup }}</div>
            <div class="metric-label">今日待跟进客户</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card success">
            <div class="metric-icon"><el-icon><Box /></el-icon></div>
            <div class="metric-value">¥{{ (metrics.netContribution / 10000).toFixed(2) }}万</div>
            <div class="metric-label">AI净贡献</div>
          </div>
        </el-col>
      </el-row>
    </div>

    <!-- 选项卡 -->
    <el-tabs v-model="activeTab" class="marketing-tabs">
      <!-- 商业测试中心 -->
      <el-tab-pane label="📦 商业测试中心" name="testing">
        <CommercialTestingCenter />
      </el-tab-pane>

      <!-- 营销活动 -->
      <el-tab-pane label="营销活动" name="campaigns">
        <CampaignList @create="handleNewCampaign" />
      </el-tab-pane>

      <!-- 客户开发 -->
      <el-tab-pane label="客户开发" name="customers">
        <CustomerList @create="handleNewCustomer" />
      </el-tab-pane>

      <!-- 询盘中心 -->
      <el-tab-pane label="询盘中心" name="inquiries">
        <InquiryList @create="handleNewInquiry" />
      </el-tab-pane>

      <!-- 销售跟进 -->
      <el-tab-pane label="销售跟进" name="followup">
        <FollowupList />
      </el-tab-pane>

      <!-- 内容日历 -->
      <el-tab-pane label="内容日历" name="calendar">
        <ContentCalendar />
      </el-tab-pane>

      <!-- 数据分析 -->
      <el-tab-pane label="数据分析" name="analytics">
        <Analytics />
      </el-tab-pane>
    </el-tabs>

    <!-- 新建营销活动弹窗 -->
    <el-dialog v-model="showCampaignDialog" title="新建营销活动" width="600px" :close-on-click-modal="false">
      <CampaignForm @submit="handleCampaignSubmit" @cancel="showCampaignDialog = false" />
    </el-dialog>

    <!-- 新建客户弹窗 -->
    <el-dialog v-model="showCustomerDialog" title="新建潜在客户" width="600px" :close-on-click-modal="false">
      <CustomerForm @submit="handleCustomerSubmit" @cancel="showCustomerDialog = false" />
    </el-dialog>

    <!-- 新建询盘弹窗 -->
    <el-dialog v-model="showInquiryDialog" title="新建询盘" width="600px" :close-on-click-modal="false">
      <InquiryForm @submit="handleInquirySubmit" @cancel="showInquiryDialog = false" />
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue';
import CampaignList from './components/CampaignList.vue';
import CustomerList from './components/CustomerList.vue';
import InquiryList from './components/InquiryList.vue';
import FollowupList from './components/FollowupList.vue';
import ContentCalendar from './components/ContentCalendar.vue';
import Analytics from './components/Analytics.vue';
import CampaignForm from './components/CampaignForm.vue';
import CustomerForm from './components/CustomerForm.vue';
import InquiryForm from './components/InquiryForm.vue';
import CommercialTestingCenter from './CommercialTestingCenter.vue';
import { Plus, Monitor, User, Money, Box, Setting, UserFilled } from '@element-plus/icons-vue';

// 激活的选项卡
const activeTab = ref('testing');

// 经营数据
const metrics = reactive({
  activeCustomers: 0,
  inquiries: 0,
  quoteAmount: 0,
  profit: 0,
  runningCost: 3000,
  roi: 0,
  pendingFollowup: 0,
  netContribution: 0,
});

// 弹窗状态
const showCampaignDialog = ref(false);
const showCustomerDialog = ref(false);
const showInquiryDialog = ref(false);

// 加载经营数据
async function loadMetrics() {
  // TODO: 调用 API 加载真实数据
  // 示例数据（实际应从 ZZERP 获取）
  metrics.activeCustomers = 0;
  metrics.inquiries = 0;
  metrics.quoteAmount = 0;
  metrics.profit = 0;
  metrics.runningCost = 3000;
  metrics.roi = metrics.profit > 0 ? (metrics.profit / metrics.runningCost).toFixed(1) : 0;
  metrics.pendingFollowup = 0;
  metrics.netContribution = metrics.profit - metrics.runningCost;
}

// 处理新建营销活动
function handleNewCampaign() {
  showCampaignDialog.value = true;
}

// 处理新建客户
function handleNewCustomer() {
  showCustomerDialog.value = true;
}

// 处理新建询盘
function handleNewInquiry() {
  showInquiryDialog.value = true;
}

// 处理提交营销活动
function handleCampaignSubmit(data) {
  console.log('提交营销活动:', data);
  showCampaignDialog.value = false;
  // TODO: 调用 API 创建营销活动
}

// 处理提交客户
function handleCustomerSubmit(data) {
  console.log('提交客户:', data);
  showCustomerDialog.value = false;
  // TODO: 调用 API 创建客户
}

// 处理提交询盘
function handleInquirySubmit(data) {
  console.log('提交询盘:', data);
  showInquiryDialog.value = false;
  // TODO: 调用 API 创建询盘
}

onMounted(() => {
  loadMetrics();
});
</script>

<style scoped>
.zz-marketing {
  padding: 20px;
  min-height: 100vh;
}

.marketing-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.marketing-header h1 {
  margin: 0;
  font-size: 24px;
  color: #303133;
}

.marketing-metrics {
  margin-bottom: 24px;
}

.metric-card {
  background: white;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  display: flex;
  align-items: center;
}

.metric-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: #ecf5ff;
  color: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 16px;
}

.metric-value {
  font-size: 24px;
  font-weight: bold;
  color: #303133;
  margin-right: 16px;
}

.metric-label {
  color: #909399;
  font-size: 14px;
}

.metric-card.highlight {
  background: linear-gradient(135deg, #fef0f0 0%, #ffe0e0 100%);
}

.metric-card.highlight .metric-icon {
  background: #fef2f2;
  color: #f56c6c;
}

.metric-card.success {
  background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
}

.metric-card.success .metric-icon {
  background: #ecf5ff;
  color: #67c23a;
}

.marketing-tabs {
  background: white;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}
</style>
