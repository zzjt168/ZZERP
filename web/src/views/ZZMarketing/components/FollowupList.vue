<template>
  <div class="followup-list">
    <!-- 搜索过滤 -->
    <div class="filter-bar">
      <el-input
        v-model="searchKeyword"
        placeholder="搜索跟进记录..."
        clearable
        style="width: 300px"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
      
      <el-select v-model="statusFilter" placeholder="状态" clearable style="width: 150px">
        <el-option label="全部" value="" />
        <el-option label="待执行" value="pending" />
        <el-option label="已完成" value="completed" />
        <el-option label="已超期" value="overdue" />
      </el-select>
      
      <el-select v-model="typeFilter" placeholder="类型" clearable style="width: 150px">
        <el-option label="全部" value="" />
        <el-option label="自动跟进" value="auto" />
        <el-option label="手动跟进" value="manual" />
        <el-option label="AI生成" value="ai" />
      </el-select>
    </div>

    <!-- 跟进列表 -->
    <el-table :data="followups" stripe style="width: 100%" v-loading="loading">
      <el-table-column prop="title" label="跟进标题" min-width="200" />
      <el-table-column prop="customerName" label="客户名称" width="150" />
      <el-table-column prop="type" label="类型" width="100">
        <template #default="scope">
          <el-tag size="small" :type="getTypeType(scope.row.type)">{{ getTypeText(scope.row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100">
        <template #default="scope">
          <el-tag :type="getStatusType(scope.row.status)">{{ getStatusText(scope.row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="scheduledTime" label="计划时间" width="160" />
      <el-table-column prop="executedTime" label="实际时间" width="160" />
      <el-table-column prop="nextAction" label="下一步行动" min-width="200" />
      <el-table-column prop="result" label="跟进结果" min-width="200" />
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="scope">
          <el-button size="small" @click="handleEdit(scope.row)">编辑</el-button>
          <el-button 
            size="small" 
            type="primary" 
            @click="handleExecute(scope.row)"
            :disabled="scope.row.status !== 'pending'"
          >
            执行
          </el-button>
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
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { Search } from '@element-plus/icons-vue';

// 搜索关键词
const searchKeyword = ref('');
const statusFilter = ref('');
const typeFilter = ref('');

// 跟进列表
const followups = ref([]);

// 分页
const currentPage = ref(1);
const pageSize = ref(10);
const total = ref(0);

// 加载状态
const loading = ref(false);

// 获取状态类型
function getStatusType(status) {
  const types = {
    pending: 'warning',
    completed: 'success',
    overdue: 'danger',
  };
  return types[status] || 'info';
}

// 获取状态文本
function getStatusText(status) {
  const texts = {
    pending: '待执行',
    completed: '已完成',
    overdue: '已超期',
  };
  return texts[status] || status;
}

// 获取类型类型
function getTypeType(type) {
  const types = {
    auto: 'info',
    manual: 'primary',
    ai: 'warning',
  };
  return types[type] || 'info';
}

// 获取类型文本
function getTypeText(type) {
  const texts = {
    auto: '自动',
    manual: '手动',
    ai: 'AI',
  };
  return texts[type] || type;
}

// 处理编辑
function handleEdit(followup) {
  ElMessage.info(`编辑跟进: ${followup.title}`);
  // TODO: 编辑跟进
}

// 处理执行
function handleExecute(followup) {
  ElMessage.info(`执行跟进: ${followup.title}`);
  // TODO: 执行跟进
}

// 加载跟进列表
async function loadFollowups() {
  loading.value = true;
  try {
    // TODO: 调用 API
    followups.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  loadFollowups();
});
</script>

<style scoped>
.followup-list {
  padding: 20px;
}

.filter-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}
</style>
