<script setup>
// AI客户宝：获客、销售、成交、利润
defineOptions({ name: 'AiCustomerHome' });
import { ref, onMounted } from 'vue';
import { User, Monitor, Box, Document, Warning, BugReport } from '@element-plus/icons-vue';
import { ElMessage } from 'element-plus';
import { fetchMetrics, fetchDormantCustomers, fetchTopSellers, activateAllDormantCustomers, analyzeCustomer, generateActivationMessage, activateCustomer } from '@/api/aiSmart';
import { essenceFindData, essenceFindDirection, essenceGetLoopStatus } from '@/api/smart';
import { useRouter } from 'vue-router';

// 经营数据
const metrics = ref({
  activeCustomers: 0,
  dormantCustomers: 0,
  totalCustomers: 0,
  totalOrders: 0,
  todayNewCustomers: 0,
  todayNewOrders: 0,
  thisMonthProfit: 0,
  aiProfit: 0,
});

// 销售业绩
const topSellers = ref([]);

// 沉睡客户列表
const dormantCustomers = ref([]);
const dormantCustomersPage = ref(1);
const dormantCustomersTotal = ref(0);
const loading = ref(false);

// AI洞察
const insights = ref([]);

// 激活 loading
const activating = ref(false);
const activateAllLoading = ref(false);

// 打开客户激活策略弹窗
const showActivateDialog = ref(false);
const selectedCustomer = ref(null);

// 处理洞察操作
async function handleInsightAction(insight) {
  ElMessage.info(`执行操作: ${insight.action}`);
  // TODO: 实现具体的洞察操作逻辑
}

// 加载经营数据
async function loadMetrics() {
  try {
    const data = await fetchMetrics();
    metrics.value = {
      activeCustomers: data.activeCustomers || 0,
      dormantCustomers: data.dormantCustomers || 0,
      totalCustomers: data.totalCustomers || 0,
      totalOrders: data.totalOrders || 0,
      todayNewCustomers: data.todayNewCustomers || 0,
      todayNewOrders: data.todayNewOrders || 0,
      thisMonthProfit: data.thisMonthProfit || 0,
      aiProfit: data.aiProfit || 0,
    };
  } catch (err) {
    console.error('加载经营数据失败:', err);
  }
}

async function loadDormantCustomers() {
  try {
    loading.value = true;
    const data = await fetchDormantCustomers(dormantCustomersPage.value, 20);
    dormantCustomers.value = data.list || [];
    dormantCustomersTotal.value = data.total || 0;
  } catch (err) {
    console.error('加载沉睡客户列表失败:', err);
  } finally {
    loading.value = false;
  }
}

async function loadTopSellers() {
  try {
    const data = await fetchTopSellers();
    topSellers.value = data || [];
  } catch (err) {
    console.error('加载销售业绩失败:', err);
  }
}

async function loadInsights() {
  try {
    const data = await import('@/api/aiSmart').then(m => m.fetchInsights());
    insights.value = data || [];
  } catch (err) {
    console.error('加载AI洞察失败:', err);
  }
}

// 路由跳转
const router = useRouter();

// 打开AI优化闭环面板
function openEssencePanel(step = 'find') {
  router.push(`/ai/smart/essence?step=${step}`);
}

// 激活操作
async function handleActivateAll() {
  try {
    activateAllLoading.value = true;
    await activateAllDormantCustomers();
    await loadDormantCustomers();
    ElMessage.success('已发送激活请求到所有沉睡客户');
  } catch (err) {
    ElMessage.error('激活失败: ' + err.message);
  } finally {
    activateAllLoading.value = false;
  }
}

// 打开客户激活策略弹窗
async function handleActivate(customer) {
  try {
    showActivateDialog.value = true;
    selectedCustomer.value = customer;
    
    // 预加载客户分析
    const analysis = await analyzeCustomer(customer.name);
    console.log('客户分析:', analysis);
  } catch (err) {
    ElMessage.error('分析客户失败: ' + err.message);
  }
}

async function confirmActivation() {
  if (!selectedCustomer.value) return;
  
  try {
    activating.value = true;
    
    // 生成激活话术
    const message = await generateActivationMessage(selectedCustomer.value.name, 'wechat');
    console.log('激活话术:', message);
    
    // 发送激活请求
    await activateCustomer(selectedCustomer.value.name);
    
    // 关闭弹窗
    showActivateDialog.value = false;
    
    // 刷新列表
    await loadDormantCustomers();
    
    ElMessage.success('激活请求已发送');
  } catch (err) {
    ElMessage.error('激活失败: ' + err.message);
  } finally {
    activating.value = false;
  }
}

onMounted(() => {
  loadMetrics();
  loadDormantCustomers();
  loadTopSellers();
  loadInsights();
});

// AI 优化闭环状态检查
const loopStatus = ref(null);

async function checkLoopStatus() {
  try {
    const status = await essenceGetLoopStatus();
    loopStatus.value = status;
  } catch (err) {
    console.error('检查AI优化闭环状态失败:', err);
  }
}

onMounted(() => {
  checkLoopStatus();
});
</script>

<template>
  <div class="ai-customer-home">
    <!-- 顶部经营数据仪表盘 -->
    <div class="ai-metrics-grid">
      <div class="metric-card">
        <div class="metric-icon"><el-icon><User /></el-icon></div>
        <div class="metric-value">{{ metrics.totalCustomers }}</div>
        <div class="metric-label">客户总数</div>
      </div>
      <div class="metric-card">
        <div class="metric-icon"><el-icon><Monitor /></el-icon></div>
        <div class="metric-value">{{ metrics.activeCustomers }}</div>
        <div class="metric-label">55天活跃</div>
      </div>
      <div class="metric-card highlight">
        <div class="metric-icon"><el-icon><Monitor /></el-icon></div>
        <div class="metric-value">{{ metrics.dormantCustomers }}</div>
        <div class="metric-label">55天沉睡</div>
      </div>
      <div class="metric-card success">
        <div class="metric-icon"><el-icon><Box /></el-icon></div>
        <div class="metric-value">{{ metrics.totalOrders }}</div>
        <div class="metric-label">历史订单</div>
      </div>
    </div>

    <!-- 沉睡客户激活策略弹窗 -->
    <el-dialog v-model="showActivateDialog" title="智能激活策略" width="500px" align-center>
      <div v-if="selectedCustomer" class="activate-strategy">
        <div class="strategy-section">
          <h4>客户基本信息</h4>
          <p class="customer-name">{{ selectedCustomer.name }}</p>
          <p class="customer-info">最后成交: {{ selectedCustomer.lastOrder }} | 历史利润: ¥{{ selectedCustomer.profit }}</p>
        </div>
        
        <div class="strategy-section">
          <h4>AI智能分析</h4>
          <p class="analysis-result">基于历史订单分析，该客户有较高的复购潜力</p>
        </div>
        
        <div class="strategy-section">
          <h4>激活建议</h4>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="推荐渠道">微信消息</el-descriptions-item>
            <el-descriptions-item label="话术">
              您好！好久不见！注意到您最近没有下单，我们推出了一些新的环保包装产品，性价比更高，需要了解一下您的需求吗？
            </el-descriptions-item>
          </el-descriptions>
        </div>
        
        <div class="strategy-actions" slot="footer">
          <el-button @click="showActivateDialog = false">取消</el-button>
          <el-button type="primary" :loading="activating" @click="confirmActivation">
            发送激活消息
          </el-button>
        </div>
      </div>
    </el-dialog>
    
    <!-- 今日AI经营战报 -->
    <div class="ai-today-report">
      <h3>今日AI经营战报</h3>
      <div class="report-content">
        <div class="report-item">
          <span class="label">新增客户</span>
          <span class="value">{{ metrics.todayNewCustomers }}</span>
        </div>
        <div class="report-item">
          <span class="label">新增订单</span>
          <span class="value">{{ metrics.todayNewOrders }}</span>
        </div>
        <div class="report-item success">
          <span class="label">订单利润</span>
          <span class="value">¥{{ (metrics.thisMonthProfit / 10000).toFixed(2) }}万</span>
        </div>
        <div class="report-item success">
          <span class="label">AI贡献利润</span>
          <span class="value">¥{{ (metrics.aiProfit / 10000).toFixed(2) }}万</span>
        </div>
        <div class="report-item">
          <span class="label">AI投入成本</span>
          <span class="value">¥3万</span>
        </div>
        <div class="report-item success">
          <span class="label">AI ROI</span>
          <span class="value">{{ metrics.aiProfit > 0 ? ((metrics.aiProfit / 30000).toFixed(1)) + 'x' : '0x' }}</span>
        </div>
      </div>
    </div>

    <!-- AI 优化闭环三步走入口 -->
    <div class="ai-essence-section">
      <div class="section-header">
        <h3>🤖 AI 优化闭环三步走</h3>
        <el-button size="small" type="primary" :icon="BugReport" @click="openEssencePanel('find')">
          立即开始
        </el-button>
      </div>
      <div class="essence-cards">
        <div class="essence-card" @click="openEssencePanel('find')">
          <div class="card-icon"><el-icon><Monitor /></el-icon></div>
          <h4>第一步：找数据</h4>
          <p>自然语言查询经营数据</p>
        </div>
        <div class="essence-card" @click="openEssencePanel('direction')">
          <div class="card-icon"><el-icon><Warning /></el-icon></div>
          <h4>第二步：找方向</h4>
          <p>AI分析问题并生成建议</p>
        </div>
        <div class="essence-card" @click="openEssencePanel('kill')">
          <div class="card-icon"><el-icon><BugReport /></el-icon></div>
          <h4>第三步：消灭问题</h4>
          <p>执行优化方案</p>
        </div>
      </div>
    </div>

    <!-- AI智能建议卡片 -->
    <div class="ai-insights-section" v-if="insights.length > 0">
      <h3>💡 AI智能建议</h3>
      <div class="insights-grid">
        <div v-for="(insight, index) in insights" :key="index" class="insight-card" :class="`is-${insight.priority}`">
          <el-icon class="insight-icon"><Warning /></el-icon>
          <div class="insight-content">
            <h4>{{ insight.title }}</h4>
            <p>{{ insight.content }}</p>
            <el-button size="small" type="primary" @click="handleInsightAction(insight)">
              {{ insight.action }}
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 55天沉睡客户列表 -->
    <div class="ai-dormant-section">
      <div class="section-header">
        <h3>55天沉睡客户 ({{ dormantCustomersTotal }}家)</h3>
        <el-button size="small" type="danger" :loading="activateAllLoading" @click="handleActivateAll">
          <el-icon><User /></el-icon>一键激活
        </el-button>
      </div>
      <el-table :data="dormantCustomers" stripe style="width: 100%" v-loading="loading">
        <el-table-column prop="name" label="客户名称" width="280" />
        <el-table-column prop="lastOrder" label="最后成交" width="120" />
        <el-table-column prop="profit" label="历史利润">
          <template #default="scope">
            ¥{{ Number(scope.row.profit).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="scope">
            <el-button size="small" type="primary" @click="handleActivate(scope.row)">激活</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 销售业绩TOP10 -->
    <div class="ai-sellers-section">
      <h3>销售业绩TOP10</h3>
      <el-table :data="topSellers" stripe style="width: 100%">
        <el-table-column type="index" label="#" width="60" />
        <el-table-column prop="name" label="销售员" width="120" />
        <el-table-column prop="orders" label="订单数" width="80" />
        <el-table-column prop="amount" label="总金额">
          <template #default="scope">
            ¥{{ Number(scope.row.amount).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column prop="profit" label="利润">
          <template #default="scope">
            ¥{{ Number(scope.row.profit).toFixed(2) }}
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.ai-customer-home {
  padding: 20px;
}

.ai-metrics-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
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

.ai-today-report {
  background: white;
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.ai-today-report h3 {
  margin: 0 0 16px 0;
  font-size: 18px;
  color: #303133;
}

.report-content {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.report-item {
  display: flex;
  flex-direction: column;
}

.report-item .label {
  color: #909399;
  font-size: 14px;
  margin-bottom: 4px;
}

.report-item .value {
  font-size: 18px;
  font-weight: bold;
  color: #303133;
}

.report-item.success .value {
  color: #67c23a;
}

.ai-dormant-section, .ai-sellers-section {
  background: white;
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.section-header h3 {
  margin: 0;
  font-size: 18px;
  color: #303133;
}

.ai-sellers-section h3 {
  margin: 0 0 16px 0;
}

/* AI智能建议卡片 */
.ai-insights-section {
  background: white;
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.ai-insights-section h3 {
  margin: 0 0 16px 0;
  font-size: 18px;
  color: #303133;
  display: flex;
  align-items: center;
  gap: 8px;
}

.insights-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.insight-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px;
  background: #f8f9fa;
  transition: all 0.3s;
}

.insight-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  border-color: #409eff;
}

.insight-card.is-high {
  border-left: 4px solid #f56c6c;
}

.insight-card.is-medium {
  border-left: 4px solid #e6a23c;
}

.insight-card.is-low {
  border-left: 4px solid #67c23a;
}

.insight-icon {
  font-size: 24px;
  color: #409eff;
  margin-bottom: 12px;
}

.insight-content h4 {
  margin: 0 0 8px 0;
  font-size: 16px;
  color: #303133;
}

.insight-content p {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #606266;
  line-height: 1.5;
}

/* 沉睡客户激活策略弹窗样式 */
.activate-strategy {
  padding: 16px;
}

.strategy-section {
  margin-bottom: 20px;
}

.strategy-section h4 {
  margin: 0 0 8px 0;
  font-size: 16px;
  color: #303133;
}

.customer-name {
  font-weight: bold;
  font-size: 16px;
  color: #303133;
}

.customer-info {
  color: #606266;
  font-size: 14px;
}

.analysis-result {
  background: #f8f9fa;
  padding: 12px;
  border-radius: 4px;
  color: #606266;
  font-size: 14px;
  line-height: 1.5;
}

.strategy-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 16px;
}

.strategy-actions :deep(.el-button) {
  min-height: var(--zz-tap-min);
}

/* AI 优化闭环三步走样式 */
.ai-essence-section {
  background: white;
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.ai-essence-section h3 {
  margin: 0 0 16px 0;
  font-size: 18px;
  color: #303133;
  display: flex;
  align-items: center;
  gap: 8px;
}

.essence-cards {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.essence-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 20px;
  background: #f8f9fa;
  cursor: pointer;
  transition: all 0.3s;
}

.essence-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  border-color: #409eff;
  transform: translateY(-2px);
}

.card-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: #ecf5ff;
  color: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
}

.essence-card h4 {
  margin: 0 0 8px 0;
  font-size: 16px;
  color: #303133;
}

.essence-card p {
  margin: 0;
  font-size: 14px;
  color: #606266;
  line-height: 1.5;
}
</style>
