<template>
  <div class="inquiry-list">
    <!-- 搜索过滤 -->
    <div class="filter-bar">
      <el-input
        v-model="searchKeyword"
        placeholder="搜索询盘..."
        clearable
        style="width: 300px"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
      
      <el-select v-model="statusFilter" placeholder="状态" clearable style="width: 150px">
        <el-option label="全部" value="" />
        <el-option label="待分配" value="pending" />
        <el-option label="待报价" value="quoted" />
        <el-option label="待跟进" value="followup" />
        <el-option label="已成交" value="closed" />
      </el-select>
      
      <el-select v-model="priorityFilter" placeholder="优先级" clearable style="width: 150px">
        <el-option label="全部" value="" />
        <el-option label="高优先级" value="high" />
        <el-option label="中优先级" value="medium" />
        <el-option label="低优先级" value="low" />
      </el-select>
      
      <el-button type="primary" @click="handleCreate">新建</el-button>
    </div>

    <!-- 询盘列表 -->
    <el-table :data="inquiries" stripe style="width: 100%" v-loading="loading">
      <el-table-column prop="inquiryNo" label="询盘编号" width="120" />
      <el-table-column prop="customerName" label="客户名称" width="150" />
      <el-table-column prop="subject" label="询盘主题" min-width="200" />
      <el-table-column prop="product" label="产品" width="150" />
      <el-table-column prop="quantity" label="数量" width="100" />
      <el-table-column prop="unit" label="单位" width="80" />
      <el-table-column prop="price" label="预期价格" width="120">
        <template #default="scope">
          ¥{{ Number(scope.row.price).toFixed(2) }}
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100">
        <template #default="scope">
          <el-tag :type="getStatusType(scope.row.status)">{{ getStatusText(scope.row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="priority" label="优先级" width="100">
        <template #default="scope">
          <el-tag :type="getPriorityType(scope.row.priority)">{{ getPriorityText(scope.row.priority) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="createdAt" label="创建时间" width="160" />
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="scope">
          <el-button size="small" @click="handleView(scope.row)">查看</el-button>
          <el-button size="small" type="primary" @click="handleQuote(scope.row)">报价</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <el-pagination
      v-model:current-page="currentPage"
      v-model:page-size="pageSize"
      :total="total"
      layout="total, prev, pager, next, sizes"
    />

    <!-- 询盘弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="600px">
      <InquiryForm :inquiry="selectedInquiry" @submit="handleFormSubmit" @cancel="dialogVisible = false" />
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue';
import InquiryForm from './InquiryForm.vue';
import { Search } from '@element-plus/icons-vue';

// 搜索关键词
const searchKeyword = ref('');
const statusFilter = ref('');
const priorityFilter = ref('');

// 询盘列表
const inquiries = ref([]);

// 分页
const currentPage = ref(1);
const pageSize = ref(10);
const total = ref(0);

// 加载状态
const loading = ref(false);

// 弹窗状态
const dialogVisible = ref(false);
const dialogTitle = ref('新建询盘');
const selectedInquiry = ref(null);

// 获取状态类型
function getStatusType(status) {
  const types = {
    pending: 'info',
    quoted: 'warning',
    followup: 'primary',
    closed: 'success',
  };
  return types[status] || 'info';
}

// 获取状态文本
function getStatusText(status) {
  const texts = {
    pending: '待分配',
    quoted: '已报价',
    followup: '待跟进',
    closed: '已成交',
  };
  return texts[status] || status;
}

// 获取优先级类型
function getPriorityType(priority) {
  const types = {
    low: 'success',
    medium: 'warning',
    high: 'danger',
  };
  return types[priority] || 'info';
}

// 获取优先级文本
function getPriorityText(priority) {
  const texts = {
    low: '低',
    medium: '中',
    high: '高',
  };
  return texts[priority] || priority;
}

// 处理创建
function handleCreate() {
  selectedInquiry.value = null;
  dialogTitle.value = '新建询盘';
  dialogVisible.value = true;
}

// 处理查看
function handleView(inquiry) {
  ElMessage.info(`查看询盘: ${inquiry.inquiryNo}`);
  // TODO: 跳转到询盘详情
}

// 处理报价
function handleQuote(inquiry) {
  ElMessage.info(`开始报价: ${inquiry.inquiryNo}`);
  // TODO: 跳转到报价页面
}

// 处理表单提交
function handleFormSubmit(data) {
  ElMessage.success('保存成功');
  dialogVisible.value = false;
  loadInquiries();
}

// 加载询盘列表
async function loadInquiries() {
  loading.value = true;
  try {
    // TODO: 调用 API
    inquiries.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  loadInquiries();
});
</script>

<style scoped>
.inquiry-list {
  padding: 20px;
}

.filter-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}
</style>
