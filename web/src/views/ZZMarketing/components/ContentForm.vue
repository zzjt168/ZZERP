<template>
  <div class="content-form">
    <el-form ref="formRef" :model="formData" :rules="rules" label-width="100px">
      <el-form-item label="内容标题" prop="title">
        <el-input v-model="formData.title" placeholder="请输入内容标题" />
      </el-form-item>

      <el-form-item label="平台类型" prop="platform">
        <el-select v-model="formData.platform" placeholder="请选择发布平台">
          <el-option label="抖音" value="douyin" />
          <el-option label="小红书" value="xiaohongshu" />
          <el-option label="快手" value="kuaishou" />
          <el-option label="TikTok" value="tiktok" />
          <el-option label="YouTube" value="youtube" />
          <el-option label="Facebook" value="facebook" />
          <el-option label="Instagram" value="instagram" />
        </el-select>
      </el-form-item>

      <el-form-item label="内容类型" prop="content_type">
        <el-select v-model="formData.content_type" placeholder="请选择内容类型">
          <el-option label="短视频" value="short_video" />
          <el-option label="长视频" value="long_video" />
          <el-option label="图文" value="图文" />
          <el-option label="直播" value="live" />
        </el-select>
      </el-form-item>

      <el-form-item label="发布时间" prop="scheduledTime">
        <el-date-picker
          v-model="formData.scheduledTime"
          type="datetime"
          placeholder="选择发布时间"
          style="width: 100%"
        />
      </el-form-item>

      <el-form-item label="内容描述" prop="content">
        <el-input v-model="formData.content" type="textarea" :rows="4" placeholder="请输入内容描述" />
      </el-form-item>

      <el-form-item label="预计触达" prop="reach">
        <el-input-number v-model="formData.reach" :min="0" placeholder="请输入预计触达人数" />
      </el-form-item>

      <el-form-item label="预计互动" prop="engagement">
        <el-input-number v-model="formData.engagement" :min="0" placeholder="请输入预计互动次数" />
      </el-form-item>

      <el-form-item label="状态" prop="status">
        <el-radio-group v-model="formData.status">
          <el-radio label="draft">草稿</el-radio>
          <el-radio label="scheduled">已计划</el-radio>
          <el-radio label="published">已发布</el-radio>
          <el-radio label="cancelled">已取消</el-radio>
        </el-radio-group>
      </el-form-item>
    </el-form>

    <div class="form-actions">
      <el-button @click="$emit('cancel')">取消</el-button>
      <el-button type="primary" @click="handleSubmit">提交</el-button>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue';

const props = defineProps({
  modelValue: {
    type: Object,
    default: () => {}
  }
});

const emit = defineEmits(['submit', 'cancel']);

const formRef = ref(null);

const formData = reactive({
  title: '',
  platform: 'douyin',
  content_type: 'short_video',
  scheduledTime: null,
  content: '',
  reach: 0,
  engagement: 0,
  status: 'draft'
});

const rules = {
  title: [{ required: true, message: '请输入内容标题', trigger: 'blur' }],
  platform: [{ required: true, message: '请选择发布平台', trigger: 'change' }],
  content_type: [{ required: true, message: '请选择内容类型', trigger: 'change' }],
  scheduledTime: [{ required: true, message: '请选择发布时间', trigger: 'change' }],
  content: [{ required: true, message: '请输入内容描述', trigger: 'blur' }]
};

function handleSubmit() {
  formRef.value.validate((valid) => {
    if (valid) {
      emit('submit', formData);
    }
  });
}
</script>

<style scoped>
.content-form {
  padding: 20px;
}
.form-actions {
  margin-top: 20px;
  text-align: right;
}
</style>
