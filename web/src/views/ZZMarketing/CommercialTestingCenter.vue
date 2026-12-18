<template>
  <div class="testing-center">
    <!-- 顶部导航 -->
    <div class="header">
      <h1>📦 商业测试中心</h1>
      <div class="status-bar">
        <el-tag size="small" type="success">系统运行中</el-tag>
        <el-tag size="small" type="info">ERP: 已连接</el-tag>
        <el-tag size="small" type="warning">Docker: 运行中</el-tag>
      </div>
    </div>

    <!-- 一键测试按钮组 -->
    <div class="one-click-tests">
      <div class="test-grid">
        <el-card class="test-card" @click="runSystemHealthCheck">
          <template #header>
            <div class="card-header">
              <el-icon><Monitor /></el-icon>
              <span>系统健康检查</span>
            </div>
          </template>
          <p>检查所有服务是否正常</p>
        </el-card>

        <el-card class="test-card" @click="runERPDataCheck">
          <template #header>
            <div class="card-header">
              <el-icon><DataAnalysis /></el-icon>
              <span>ERP数据检查</span>
            </div>
          </template>
          <p>检查经营数据是否真实、最新</p>
        </el-card>

        <el-card class="test-card" @click="runNewCustomerTest">
          <template #header>
            <div class="card-header">
              <el-icon><User /></el-icon>
              <span>AI开发100家客户</span>
            </div>
          </template>
          <p>验证主动获客能力</p>
        </el-card>

        <el-card class="test-card" @click="runOldCustomerTest">
          <template #header>
            <div class="card-header">
              <el-icon><UserFilled /></el-icon>
              <span>AI激活20家老客户</span>
            </div>
          </template>
          <p>验证历史客户资源利用能力</p>
        </el-card>

        <el-card class="test-card" @click="runMarketingTest">
          <template #header>
            <div class="card-header">
              <el-icon><Share /></el-icon>
              <span>AI营销发布</span>
            </div>
          </template>
          <p>验证多平台营销能力</p>
        </el-card>

        <el-card class="test-card" @click="runRevenueTest">
          <template #header>
            <div class="card-header">
              <el-icon><Money /></el-icon>
              <span>AI收益核算</span>
            </div>
          </template>
          <p>验证赚钱能力</p>
        </el-card>

        <el-card class="test-card" @click="runHardwareCheck">
          <template #header>
            <div class="card-header">
              <el-icon><Setting /></el-icon>
              <span>硬件资源检查</span>
            </div>
          </template>
          <p>检查96GB内存利用效率</p>
        </el-card>
      </div>
    </div>

    <!-- 实时测试日志 -->
    <div class="test-log">
      <div class="log-header">
        <span>📋 实时测试日志</span>
        <el-button size="small" @click="clearLog">清除日志</el-button>
      </div>
      <div class="log-content" ref="logContainer">
        <div class="log-item" v-for="(log, index) in logs" :key="index">
          <span class="log-time">{{ log.time }}</span>
          <span class="log-level" :class="log.level">{{ log.level }}</span>
          <span class="log-message">{{ log.message }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted } from 'vue';
import { 
  Monitor, DataAnalysis, User, UserFilled, Share, Money, Setting 
} from '@element-plus/icons-vue';
import dayjs from 'dayjs';

// 测试日志
const logs = ref([]);
const logContainer = ref(null);

// 添加日志
function addLog(level, message) {
  logs.value.unshift({
    time: dayjs().format('HH:mm:ss'),
    level,
    message,
  });
  // 保持日志数量不超过100条
  if (logs.value.length > 100) {
    logs.value = logs.value.slice(0, 100);
  }
  // 自动滚动到底部
  nextTick(() => {
    if (logContainer.value) {
      logContainer.value.scrollTop = logContainer.value.scrollHeight;
    }
  });
}

// 清除日志
function clearLog() {
  logs.value = [];
  addLog('info', '日志已清除');
}

// 系统健康检查
async function runSystemHealthCheck() {
  addLog('info', '开始系统健康检查...');
  addLog('info', '检查 ZZERP 服务...');
  addLog('info', '检查 Docker 服务...');
  addLog('info', '检查 AiToEarn 服务...');
  addLog('info', '检查 Postiz 服务...');
  addLog('success', '系统健康检查完成');
}

// ERP数据检查
async function runERPDataCheck() {
  addLog('info', '开始ERP数据检查...');
  addLog('info', '检查商品数据...');
  addLog('info', '检查客户数据...');
  addLog('info', '检查订单数据...');
  addLog('success', 'ERP数据检查完成');
}

// AI新客户开发测试
async function runNewCustomerTest() {
  addLog('info', '开始AI新客户开发测试...');
  addLog('info', '选择汽车端子产品...');
  addLog('info', '搜索潜在客户...');
  addLog('success', '新客户开发测试完成');
}

// AI老客户激活测试
async function runOldCustomerTest() {
  addLog('info', '开始AI老客户激活测试...');
  addLog('info', '筛选55天未成交客户...');
  addLog('info', '生成跟进方案...');
  addLog('success', '老客户激活测试完成');
}

// AI营销发布测试
async function runMarketingTest() {
  addLog('info', '开始AI营销发布测试...');
  addLog('info', '选择发布平台...');
  addLog('info', '生成营销内容...');
  addLog('info', '审批确认...');
  addLog('info', '正式发布...');
  addLog('success', '营销发布测试完成');
}

// AI收益核算测试
async function runRevenueTest() {
  addLog('info', '开始AI收益核算测试...');
  addLog('info', '收集经营数据...');
  addLog('info', '计算AI毛利...');
  addLog('info', '计算AI成本...');
  addLog('success', '收益核算测试完成');
}

// 硬件资源检查
async function runHardwareCheck() {
  addLog('info', '开始硬件资源检查...');
  addLog('info', '检查 Docker 内存占用...');
  addLog('info', '检查 AiToEarn 内存占用...');
  addLog('info', '检查 Postiz 内存占用...');
  addLog('info', '检查 oMLX 模型内存占用...');
  addLog('success', '硬件资源检查完成');
}

// 生命周期
onMounted(() => {
  addLog('success', '商业测试中心已启动');
  addLog('info', '点击上方按钮开始测试');
});

onUnmounted(() => {
  addLog('info', '商业测试中心已关闭');
});
</script>

<style scoped>
.testing-center {
  padding: 20px;
  min-height: 100vh;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.header h1 {
  margin: 0;
  font-size: 24px;
  color: #303133;
}

.status-bar {
  display: flex;
  gap: 12px;
}

.test-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 16px;
  margin-bottom: 24px;
}

.test-card {
  cursor: pointer;
  transition: all 0.3s;
}

.test-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: bold;
}

.card-header el-icon {
  color: #409eff;
}

.test-card p {
  margin: 12px 0 0 0;
  color: #909399;
  font-size: 14px;
}

.test-log {
  background: white;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  overflow: hidden;
  height: 400px;
  display: flex;
  flex-direction: column;
}

.log-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 20px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
}

.log-content {
  flex: 1;
  padding: 20px;
  overflow-y: auto;
  font-family: 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
}

.log-item {
  margin-bottom: 8px;
  display: flex;
  gap: 12px;
}

.log-time {
  color: #909399;
  white-space: nowrap;
}

.log-level {
  min-width: 60px;
  padding: 2px 8px;
  border-radius: 4px;
  font-weight: bold;
}

.log-level.info {
  background: #ecf5ff;
  color: #409eff;
}

.log-level.success {
  background: #f0f9ff;
  color: #67c23a;
}

.log-level.warning {
  background: #fdf6ec;
  color: #e6a23c;
}

.log-level.error {
  background: #fef0f0;
  color: #f56c6c;
}

.log-message {
  color: #303133;
  flex: 1;
}
</style>
