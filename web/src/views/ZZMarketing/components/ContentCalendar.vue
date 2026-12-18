<template>
  <div class="content-calendar">
    <!-- 日历导航 -->
    <div class="calendar-header">
      <el-button @click="prevMonth">
        <el-icon><ArrowLeft /></el-icon>
      </el-button>
      <span class="current-date">{{ currentDate }}</span>
      <el-button @click="nextMonth">
        <el-icon><ArrowRight /></el-icon>
      </el-button>
    </div>

    <!-- 内容日历 -->
    <el-table :data="calendarEvents" stripe style="width: 100%" v-loading="loading">
      <el-table-column prop="date" label="日期" width="100" />
      <el-table-column prop="platform" label="平台" width="120">
        <template #default="scope">
          <el-tag size="small">{{ getPlatformText(scope.row.platform) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="content" label="内容标题" min-width="200" />
      <el-table-column prop="status" label="状态" width="100">
        <template #default="scope">
          <el-tag :type="getStatusType(scope.row.status)">{{ getStatusText(scope.row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="scheduledTime" label="发布时间" width="160" />
      <el-table-column prop="reach" label="预计触达" width="100" />
      <el-table-column prop="engagement" label="预计互动" width="100" />
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="scope">
          <el-button size="small" @click="handleEdit(scope.row)">编辑</el-button>
          <el-button 
            size="small" 
            type="primary" 
            @click="handlePublish(scope.row)"
            :disabled="scope.row.status === 'published'"
          >
            发布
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

    <!-- 内容日历弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="600px">
      <ContentForm @submit="handleFormSubmit" @cancel="dialogVisible = false" />
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import ContentForm from './ContentForm.vue';
import { ArrowLeft, ArrowRight } from '@element-plus/icons-vue';

// 当前日期
const currentDate = ref('2026年12月');

// 日历事件
const calendarEvents = ref([]);

// 分页
const currentPage = ref(1);
const pageSize = ref(10);
const total = ref(0);

// 加载状态
const loading = ref(false);

// 弹窗状态
const dialogVisible = ref(false);
const dialogTitle = ref('新建内容');

// 获取平台文本
function getPlatformText(platform) {
  const platforms = {
    douyin: '抖音',
    xiaohongshu: '小红书',
    kuaishou: '快手',
    tiktok: 'TikTok',
    youtube: 'YouTube',
    facebook: 'Facebook',
    instagram: 'Instagram',
  };
  return platforms[platform] || platform;
}

// 获取状态类型
function getStatusType(status) {
  const types = {
    draft: 'info',
    scheduled: 'warning',
    published: 'success',
    cancelled: 'danger',
  };
  return types[status] || 'info';
}

// 获取状态文本
function getStatusText(status) {
  const texts = {
    draft: '草稿',
    scheduled: '已计划',
    published: '已发布',
    cancelled: '已取消',
  };
  return texts[status] || status;
}

// 上个月
function prevMonth() {
  // TODO: 切换到上个月
}

// 下个月
function nextMonth() {
  // TODO: 切换到下个月
}

// 处理编辑
function handleEdit(event) {
  ElMessage.info(`编辑内容: ${event.content}`);
  // TODO: 编辑内容
}

// 处理发布
function handlePublish(event) {
  ElMessage.success(`发布成功: ${event.content}`);
  // TODO: 调用 API 发布
}

// 处理表单提交
function handleFormSubmit(data) {
  ElMessage.success('保存成功');
  dialogVisible.value = false;
  loadCalendarEvents();
}

// 加载日历事件
async function loadCalendarEvents() {
  loading.value = true;
  try {
    // TODO: 调用 API
    calendarEvents.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  loadCalendarEvents();
});
</script>

<style scoped>
.content-calendar {
  padding: 20px;
}

.calendar-header {
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 20px;
}

.current-date {
  font-size: 18px;
  font-weight: bold;
  margin: 0 20px;
}
</style>
