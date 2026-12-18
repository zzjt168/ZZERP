<template>
  <div class="campaign-list">
    <!-- 搜索过滤 -->
    <div class="filter-bar">
      <el-input
        v-model="searchKeyword"
        placeholder="搜索营销活动..."
        clearable
        style="width: 300px"
        @change="handleSearch"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
      
      <el-select v-model="statusFilter" placeholder="状态" clearable style="width: 150px">
        <el-option label="全部" value="" />
        <el-option label="进行中" value="running" />
        <el-option label="已结束" value="completed" />
        <el-option label="未开始" value="pending" />
      </el-select>
      
      <el-button type="primary" @click="handleCreate">新建</el-button>
    </div>

    <!-- 营销活动列表 -->
    <el-table :data="campaigns" stripe style="width: 100%" v-loading="loading">
      <el-table-column prop="name" label="活动名称" width="250" />
      <el-table-column prop="status" label="状态" width="100">
        <template #default="scope">
          <el-tag :type="getStatusType(scope.row.status)">
            {{ getStatusText(scope.row.status) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="platforms" label="发布平台" width="150">
        <template #default="scope">
          <el-tag v-for="platform in scope.row.platforms" :key="platform" size="small" style="margin-right: 4px">
            {{ getPlatformText(platform) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop=" startDate" label="开始时间" width="150" />
      <el-table-column prop="endDate" label="结束时间" width="150" />
      <el-table-column prop="budget" label="预算" width="100">
        <template #default="scope">
          ¥{{ Number(scope.row.budget).toFixed(2) }}
        </template>
      </el-table-column>
      <el-table-column prop="roi" label="ROI" width="80">
        <template #default="scope">
          <span :class="{ success: scope.row.roi > 0, danger: scope.row.roi < 0 }">
            {{ scope.row.roi ? scope.row.roi.toFixed(2) + 'x' : '-' }}
          </span>
        </template>
      </el-table-column>
      <el-table-column prop="postsCount" label="发布内容" width="80" />
      <el-table-column prop="inquiriesCount" label="新增询盘" width="100" />
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="scope">
          <el-button size="small" @click="handleView(scope.row)">查看</el-button>
          <el-button size="small" type="primary" @click="handleEdit(scope.row)">编辑</el-button>
          <el-button size="small" type="danger" @click="handleDelete(scope.row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <el-pagination
      v-model:current-page="currentPage"
      v-model:page-size="pageSize"
      :total="total"
      layout="total, prev, pager, next, sizes"
      @size-change="handleSizeChange"
      @current-change="handlePageChange"
    />

    <!-- 营销活动弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="600px"
      :close-on-click-modal="false"
    >
      <CampaignForm :campaign="selectedCampaign" @submit="handleFormSubmit" @cancel="dialogVisible = false" />
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue';
import CampaignForm from './CampaignForm.vue';
import { Search } from '@element-plus/icons-vue';

// 搜索关键词
const searchKeyword = ref('');

// 状态过滤
const statusFilter = ref('');

// 营销活动列表
const campaigns = ref([]);

// 分页
const currentPage = ref(1);
const pageSize = ref(10);
const total = ref(0);

// 加载状态
const loading = ref(false);

// 弹窗状态
const dialogVisible = ref(false);
const dialogTitle = ref('新建营销活动');

// 选中的营销活动
const selectedCampaign = ref(null);

// 获取状态类型
function getStatusType(status) {
  const types = {
    pending: 'info',
    running: 'primary',
    completed: 'success',
    cancelled: 'danger',
  };
  return types[status] || 'info';
}

// 获取状态文本
function getStatusText(status) {
  const texts = {
    pending: '未开始',
    running: '进行中',
    completed: '已结束',
    cancelled: '已取消',
  };
  return texts[status] || status;
}

// 获取平台文本
function getPlatformText(platform) {
  const platforms = {
    douyin: '抖音',
    xiaohongshu: '小红书',
    kuaishou: '快手',
    bilibili: 'B站',
    wechat_video: '视频号',
    wechat_official: '公众号',
    tiktok: 'TikTok',
    youtube: 'YouTube',
    facebook: 'Facebook',
    instagram: 'Instagram',
    linkedin: 'LinkedIn',
  };
  return platforms[platform] || platform;
}

// 加载营销活动列表
async function loadCampaigns() {
  loading.value = true;
  try {
    // TODO: 调用 API
    const response = {
      list: [],
        total: 0,
    };
    campaigns.value = response.list;
    total.value = response.total;
  } finally {
    loading.value = false;
  }
}

// 处理搜索
function handleSearch() {
  // TODO: 调用 API 搜索
  loadCampaigns();
}

// 处理创建
function handleCreate() {
  selectedCampaign.value = null;
  dialogTitle.value = '新建营销活动';
  dialogVisible.value = true;
}

// 处理编辑
function handleEdit(campaign) {
  selectedCampaign.value = { ...campaign };
  dialogTitle.value = '编辑营销活动';
  dialogVisible.value = true;
}

// 处理删除
function handleDelete(campaign) {
  // TODO: 调用 API 删除
  ElMessage.success('删除成功');
  loadCampaigns();
}

// 处理表单提交
function handleFormSubmit(data) {
  // TODO: 调用 API 创建/更新
  ElMessage.success('保存成功');
  dialogVisible.value = false;
  loadCampaigns();
}

// 处理分页大小变化
function handleSizeChange(size) {
  pageSize.value = size;
  loadCampaigns();
}

// 处理分页变化
function handlePageChange(page) {
  currentPage.value = page;
  loadCampaigns();
}

// 处理查看
function handleView(campaign) {
  // TODO: 跳转到详情页
  ElMessage.info('查看功能开发中');
}

onMounted(() => {
  loadCampaigns();
});
</script>

<style scoped>
.campaign-list {
  padding: 20px;
}

.filter-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}

.filter-bar :deep(.el-input__prefix) {
  margin-right: 8px;
}

.success {
  color: #67c23a;
}

.danger {
  color: #f56c6c;
}
</style>
