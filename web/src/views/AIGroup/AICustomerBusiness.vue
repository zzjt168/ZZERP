<template>
  <div class="ai-customer-business">
    <!-- AI客户宝 - 销售核心业务 -->
    <div class="ai-header">
      <h1>AI客户宝 · 销售核心业务</h1>
      <p class="ai-subtitle">获客 · 销售 · 成交 · 利润</p>
    </div>
    
    <div class="ai-content">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="销售驾驶舱" name="dashboard">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#67c23a"><Trophy /></el-icon>
            <h3>销售驾驶舱开发中...</h3>
            <p class="ai-sub-desc">经营数据可视化 · 关键指标监控 · 销售战报</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="新客户开发" name="new_customer">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#409eff"><User /></el-icon>
            <h3>新客户开发开发中...</h3>
            <p class="ai-sub-desc">线索获取 · 客户筛选 · 潜在客户分析</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="企业微信" name="wechat">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#4caf50"><ChatDotRound /></el-icon>
            <h3>企业微信集成开发中...</h3>
            <p class="ai-sub-desc">客户管理 · 消息同步 · 自动回复</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="客户分级" name="grading">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#e6a23c"><Star /></el-icon>
            <h3>客户分级开发中...</h3>
            <p class="ai-sub-desc">RFM模型 · 客户价值 · 分级策略</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="老客户激活" name="activate">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#f56c6c"><Warning /></el-icon>
            <h3>老客户激活开发中...</h3>
            <p class="ai-sub-desc">沉睡客户识别 · 激活策略 · 成交跟进</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="智能回复" name="reply">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#909399"><Document /></el-icon>
            <h3>智能回复开发中...</h3>
            <p class="ai-sub-desc">多语言回复 · 智能推荐 · 上下文理解</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="智能跟进" name="followup">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#67c23a"><Monitor /></el-icon>
            <h3>智能跟进开发中...</h3>
            <p class="ai-sub-desc">跟进计划 · 自动提醒 · 跟进记录</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="产品推荐" name="recommend">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#909399"><Box /></el-icon>
            <h3>产品推荐开发中...</h3>
            <p class="ai-sub-desc">关联推荐 · 需求匹配 · 智能选品</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="销售作战" name="sales">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#e6a23c"><Trophy /></el-icon>
            <h3>销售作战开发中...</h3>
            <p class="ai-sub-desc">销售策略 · 渠道管理 · 目标跟踪</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="报价成交" name="quote">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#409eff"><Document /></el-icon>
            <h3>报价成交开发中...</h3>
            <p class="ai-sub-desc">智能报价 · 合同生成 · 成交跟踪</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="AI助手录单" name="ai_order">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#67c23a"><Monitor /></el-icon>
            <h3>AI助手录单开发中...</h3>
            <p class="ai-sub-desc">智能填单 · 历史参考 · 快速录入</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="销售利润" name="profit">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#67c23a"><Money /></el-icon>
            <h3>销售利润开发中...</h3>
            <p class="ai-sub-desc">利润分析 · 贡献统计 · 成本核算</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="ZZMarketing营销网关" name="marketing">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#409eff"><Monitor /></el-icon>
            <h3>ZZMarketing 营销网关</h3>
            <p class="ai-sub-desc">统一营销入口 · 多平台发布 · AI收益统计</p>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="📦 商业测试中心" name="commercial_testing">
          <div class="ai-placeholder">
            <el-icon :size="64" color="#e6a23c"><Setting /></el-icon>
            <h3>📦 商业测试中心</h3>
            <p class="ai-sub-desc">系统健康检查 · ERP数据测试 · AI能力验证</p>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'AICustomerBusiness' });
import { User, Trophy, ChatDotRound, Star, Warning, Document, Box, Monitor, Money, Setting } from '@element-plus/icons-vue';
import { ref } from 'vue';

const activeTab = ref('dashboard');
</script>

<style scoped>
.ai-customer-business {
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
  height: 300px;
  color: #909399;
}

.ai-sub-desc {
  font-size: 14px;
  color: #606266;
  line-height: 1.6;
}
</style>
