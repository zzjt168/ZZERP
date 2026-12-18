<template>
  <div class="analytics">
    <!-- 统计指标 -->
    <div class="metrics-grid">
      <el-row :gutter="20">
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><Monitor /></el-icon></div>
            <div class="metric-value">{{ analytics.totalCampaigns }}</div>
            <div class="metric-label">营销活动</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><Share /></el-icon></div>
            <div class="metric-value">{{ analytics.totalPosts }}</div>
            <div class="metric-label">内容发布</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><User /></el-icon></div>
            <div class="metric-value">{{ analytics.totalInquiries }}</div>
            <div class="metric-label">新增询盘</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><Money /></el-icon></div>
            <div class="metric-value">¥{{ (analytics.totalProfit / 10000).toFixed(2) }}万</div>
            <div class="metric-label">总毛利</div>
          </div>
        </el-col>
      </el-row>

      <el-row :gutter="20" style="margin-top: 20px">
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><Setting /></el-icon></div>
            <div class="metric-value">¥{{ (analytics.runningCost / 10000).toFixed(2) }}万</div>
            <div class="metric-label">运行成本</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><Monitor /></el-icon></div>
            <div class="metric-value">{{ analytics.roi.toFixed(1) }}x</div>
            <div class="metric-label">AI自我造血率</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><UserFilled /></el-icon></div>
            <div class="metric-value">{{ analytics.netContribution / 10000 | toWan }}万</div>
            <div class="metric-label">AI净贡献</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-icon"><el-icon><TrendCharts /></el-icon></div>
            <div class="metric-value">{{ analytics.growthRate.toFixed(1) }}%</div>
            <div class="metric-label">环比增长</div>
          </div>
        </el-col>
      </el-row>
    </div>

    <!-- 统计图表 -->
    <div class="charts-grid">
      <el-row :gutter="20">
        <el-col :span="12">
          <div class="chart-card">
            <h3>AI贡献毛利趋势</h3>
            <div ref="profitChartRef" style="height: 300px"></div>
          </div>
        </el-col>
        <el-col :span="12">
          <div class="chart-card">
            <h3>各平台发布分布</h3>
            <div ref="platformChartRef" style="height: 300px"></div>
          </div>
        </el-col>
      </el-row>

      <el-row :gutter="20" style="margin-top: 20px">
        <el-col :span="12">
          <div class="chart-card">
            <h3>询盘转化漏斗</h3>
            <div ref="funnelChartRef" style="height: 300px"></div>
          </div>
        </el-col>
        <el-col :span="12">
          <div class="chart-card">
            <h3>客户来源分布</h3>
            <div ref="sourceChartRef" style="height: 300px"></div>
          </div>
        </el-col>
      </el-row>
    </div>

    <!-- 详细数据表格 -->
    <div class="detail-table">
      <h3>详细数据</h3>
      <el-table :data="analyticsDetail" stripe>
        <el-table-column prop="date" label="日期" width="100" />
        <el-table-column prop="campaigns" label="营销活动" width="100" />
        <el-table-column prop="posts" label="内容发布" width="100" />
        <el-table-column prop="inquiries" label="新增询盘" width="100" />
        <el-table-column prop="quotes" label="报价金额" width="120">
          <template #default="scope">
            ¥{{ Number(scope.row.quotes).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column prop="profit" label="毛利" width="120">
          <template #default="scope">
            ¥{{ Number(scope.row.profit).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column prop="roi" label="ROI" width="80">
          <template #default="scope">
            {{ scope.row.roi.toFixed(2) }}x
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import * as echarts from 'echarts';
import { 
  Monitor, Share, User, Money, Setting, 
  UserFilled, TrendCharts 
} from '@element-plus/icons-vue';

// 分析数据
const analytics = ref({
  totalCampaigns: 0,
  totalPosts: 0,
  totalInquiries: 0,
  totalProfit: 0,
  runningCost: 3000,
  roi: 0,
  netContribution: 0,
  growthRate: 0,
});

// 详细数据
const analyticsDetail = ref([]);

// 图表引用
const profitChartRef = ref(null);
const platformChartRef = ref(null);
const funnelChartRef = ref(null);
const sourceChartRef = ref(null);

// 处理金额格式
function toWan(value) {
  return (value / 10000).toFixed(2);
}

// 加载分析数据
async function loadAnalytics() {
  // TODO: 调用 API 加载真实数据
  analytics.value = {
    totalCampaigns: 0,
    totalPosts: 0,
    totalInquiries: 0,
    totalProfit: 0,
    runningCost: 3000,
    roi: 0,
    netContribution: 0,
    growthRate: 0,
  };
  analyticsDetail.value = [];
}

// 初始化图表
function initCharts() {
  // AI贡献毛利趋势图
  if (profitChartRef.value) {
    const profitChart = echarts.init(profitChartRef.value);
    profitChart.setOption({
      title: { text: 'AI贡献毛利趋势' },
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value', name: '万元' },
      series: [{
        name: '毛利',
        type: 'line',
        data: [],
        smooth: true,
        itemStyle: { color: '#67c23a' },
      }],
    });
  }

  // 各平台发布分布图
  if (platformChartRef.value) {
    const platformChart = echarts.init(platformChartRef.value);
    platformChart.setOption({
      title: { text: '各平台发布分布' },
      tooltip: { trigger: 'item' },
      series: [{
        name: '发布数量',
        type: 'pie',
        radius: '60%',
        data: [],
        itemStyle: { color: '#409eff' },
      }],
    });
  }

  // 询盘转化漏斗图
  if (funnelChartRef.value) {
    const funnelChart = echarts.init(funnelChartRef.value);
    funnelChart.setOption({
      title: { text: '询盘转化漏斗' },
      tooltip: { trigger: 'item', formatter: '{a} <br/>{b}: {c}%' },
      series: [{
        name: '转化率',
        type: 'funnel',
        data: [],
        label: { show: true, position: 'inside' },
        itemStyle: { color: '#f56c6c' },
      }],
    });
  }

  // 客户来源分布图
  if (sourceChartRef.value) {
    const sourceChart = echarts.init(sourceChartRef.value);
    sourceChart.setOption({
      title: { text: '客户来源分布' },
      tooltip: { trigger: 'item' },
      series: [{
        name: '客户数量',
        type: 'pie',
        radius: '60%',
        data: [],
        itemStyle: { color: '#67c23a' },
      }],
    });
  }
}

// 更新图表
function updateCharts() {
  // TODO: 更新图表数据
}

onMounted(() => {
  loadAnalytics();
  initCharts();
  updateCharts();
});
</script>

<style scoped>
.analytics {
  padding: 20px;
}

.metrics-grid {
  margin-bottom: 20px;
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

.charts-grid {
  margin-bottom: 20px;
}

.chart-card {
  background: white;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.chart-card h3 {
  margin: 0 0 20px 0;
  font-size: 16px;
  color: #303133;
}

.detail-table {
  background: white;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.detail-table h3 {
  margin: 0 0 20px 0;
  font-size: 16px;
  color: #303133;
}
</style>
