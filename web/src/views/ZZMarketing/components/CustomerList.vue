<template>
  <div class="customer-list">
    <!-- 搜索过滤 -->
    <div class="filter-bar">
      <el-input
        v-model="searchKeyword"
        placeholder="搜索客户..."
        clearable
        style="width: 300px"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
      
      <el-select v-model="statusFilter" placeholder="状态" clearable style="width: 150px">
        <el-option label="全部" value="" />
        <el-option label="潜在客户" value="potential" />
        <el-option label="有效询盘" value="inquiry" />
        <el-option label="待跟进" value="pending" />
        <el-option label="已成交" value="closed" />
      </el-select>
      
      <el-button type="primary" @click="handleCreate">新建</el-button>
    </div>

    <!-- 客户列表 -->
    <el-table :data="customers" stripe style="width: 100%" v-loading="loading">
      <el-table-column prop="name" label="客户名称" width="200" />
      <el-table-column prop="type" label="客户类型" width="120">
        <template #default="scope">
          <el-tag size="small">{{ getCustomerTypeText(scope.row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100">
        <template #default="scope">
          <el-tag :type="getStatusType(scope.row.status)">{{ getStatusText(scope.row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="source" label="来源" width="100">
        <template #default="scope">
          <el-tag size="small">{{ getSourceText(scope.row.source) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="lastContact" label="最后联系" width="150" />
      <el-table-column prop="nextFollowup" label="下次跟进" width="150" />
      <el-table-column prop="profit" label="预计毛利" width="120">
        <template #default="scope">
          ¥{{ Number(scope.row.profit).toFixed(2) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="scope">
          <el-button size="small" @click="handleView(scope.row)">查看</el-button>
          <el-button size="small" type="primary" @click="handleFollowup(scope.row)">跟进</el-button>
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

    <!-- 客户弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="600px">
      <CustomerForm :customer="selectedCustomer" @submit="handleFormSubmit" @cancel="dialogVisible = false" />
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue';
import CustomerForm from './CustomerForm.vue';
import { Search } from '@element-plus/icons-vue';

// 搜索关键词
const searchKeyword = ref('');
const statusFilter = ref('');

// 客户列表
const customers = ref([]);

// 分页
const currentPage = ref(1);
const pageSize = ref(10);
const total = ref(0);

// 加载状态
const loading = ref(false);

// 弹窗状态
const dialogVisible = ref(false);
const dialogTitle = ref('新建客户');
const selectedCustomer = ref(null);

// 获取状态类型
function getStatusType(status) {
  const types = {
    pending: 'info',
    potential: 'info',
    inquiry: 'primary',
    closed: 'success',
  };
  return types[status] || 'info';
}

// 获取状态文本
function getStatusText(status) {
  const texts = {
    pending: '待跟进',
    potential: '潜在客户',
    inquiry: '有效询盘',
    closed: '已成交',
  };
  return texts[status] || status;
}

// 获取客户类型文本
function getCustomerTypeText(type) {
  const types = {
    manufacturer: '生产厂家',
    distributor: '经销商',
    retailer: '零售商',
    trader: '贸易商',
  };
  return types[type] || type;
}

// 获取来源文本
function getSourceText(source) {
  const sources = {
    campaign: '营销活动',
    inquiry: '询盘转化',
    referral: '客户推荐',
    web: '官网访问',
    social: '社交媒体',
  };
  return sources[source] || source;
}

// 处理创建
function handleCreate() {
  selectedCustomer.value = null;
  dialogTitle.value = '新建潜在客户';
  dialogVisible.value = true;
}

// 处理跟进
function handleFollowup(customer) {
  ElMessage.info(`开始跟进客户: ${customer.name}`);
  // TODO: 跳转到跟进页面
}

// 处理查看
function handleView(customer) {
  ElMessage.info(`查看客户: ${customer.name}`);
  // TODO: 跳转到客户详情
}

// 处理表单提交
function handleFormSubmit(data) {
  ElMessage.success('保存成功');
  dialogVisible.value = false;
  loadCustomers();
}

// 加载客户列表
async function loadCustomers() {
  loading.value = true;
  try {
    // TODO: 调用 API
    customers.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  loadCustomers();
});
</script>

<style scoped>
.customer-list {
  padding: 20px;
}

.filter-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}
</style>
