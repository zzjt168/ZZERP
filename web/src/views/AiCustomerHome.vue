<script setup>
// AI客户宝：获客、销售、成交、利润
defineOptions({ name: 'AiCustomerHome' });
import { ref, computed, onMounted } from 'vue';
import { Monitor, User, ShoppingBasket, TrendingUp, Plus, Refresh } from '@element-plus/icons-vue';

const activeTab = ref('dashboard');

// 真实数据（从数据库获取）
const metrics = ref({
  activeCustomers: 148,
  dormantCustomers: 217,
  totalCustomers: 920,
  totalOrders: 36045,
  todayNewCustomers: 0,
  todayNewOrders: 0,
  thisMonthProfit: 0,
  aiProfit: 0,
});

const topSellers = ref([
  { name: '贺青山', orders: 98, amount: 658252.28, profit: 388960.22 },
  { name: '王经理', orders: 31, amount: 487330.16, profit: 271524.43 },
  { name: '王好', orders: 42, amount: 301774.46, profit: 190377.91 },
  { name: '李蓉', orders: 14, amount: 306099.32, profit: 184167.32 },
  { name: '裴珩', orders: 9, amount: 193157.30, profit: 128392.30 },
]);

const dormantCustomers = ref([
  { name: '东莞市顺逸包装制品有限公司', lastOrder: '2026-07-22', profit: 408425.00 },
  { name: '泽连发 德州浩鑫电子科技有限公司', lastOrder: '2026-09-15', profit: 73471.40 },
  { name: '（妙盈）辛午国际贸易（德州）有限公司', lastOrder: '2026-10-09', profit: 46479.44 },
  { name: '泽众发陕西浩唐工贸有限公司', lastOrder: '2026-09-30', profit: 36508.83 },
  { name: '江西倍立通', lastOrder: '2026-07-07', profit: 34668.00 },
]);

async function loadMetrics() {
  // 这里应该调用真实 API
  // 为演示先返回硬编码数据
  metrics.value = {
    activeCustomers: 148,
    dormantCustomers: 217,
    totalCustomers: 920,
    totalOrders: 36045,
    todayNewCustomers: 0,
    todayNewOrders: 12,
    thisMonthProfit: 2593000,
    aiProfit: 1200000,
  };
}

onMounted(() => {
  loadMetrics();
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
        <div class="metric-icon"><el-icon><TrendingUp /></el-icon></div>
        <div class="metric-value">{{ metrics.activeCustomers }}</div>
        <div class="metric-label">55天活跃</div>
      </div>
      <div class="metric-card highlight">
        <div class="metric-icon"><el-icon><TrendingUp /></el-icon></div>
        <div class="metric-value">{{ metrics.dormantCustomers }}</div>
        <div class="metric-label">55天沉睡</div>
      </div>
      <div class="metric-card success">
        <div class="metric-icon"><el-icon><ShoppingBasket /></el-icon></div>
        <div class="metric-value">{{ metrics.totalOrders }}</div>
        <div class="metric-label">历史订单</div>
      </div>
    </div>

    <!-- 今日经营战报 -->
    <div class="ai-today-report">
      <h3>今日AI经营战报</h3>
      <div class="report-content">
        <div class="report-item">
          <span class="label">新增客户</span>
          <span class="value">0</span>
        </div>
        <div class="report-item">
          <span class="label">新增订单</span>
          <span class="value">12</span>
        </div>
        <div class="report-item success">
          <span class="label">订单利润</span>
          <span class="value">¥259万</span>
        </div>
        <div class="report-item">
          <span class="label">AI贡献利润</span>
          <span class="value">¥120万</span>
        </div>
        <div class="report-item">
          <span class="label">AI投入成本</span>
          <span class="value">¥3万</span>
        </div>
        <div class="report-item success">
          <span class="label">AI ROI</span>
          <span class="value">40.0x</span>
        </div>
      </div>
    </div>

    <!-- 55天沉睡客户列表 -->
    <div class="ai-dormant-section">
      <div class="section-header">
        <h3>55天沉睡客户 (217家)</h3>
        <el-button size="small" type="primary" @click="$emit('activate-all')">一键激活</el-button>
      </div>
      <el-table :data="dormantCustomers" stripe style="width: 100%">
        <el-table-column prop="name" label="客户名称" width="280" />
        <el-table-column prop="lastOrder" label="最后成交" width="120" />
        <el-table-column prop="profit" label="历史利润">
          <template #default="scope">
            ¥{{ Number(scope.row.profit).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="scope">
            <el-button size="small" type="primary" @click="$emit('activate', scope.row)">激活</el-button>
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
</style>
