<template>
  <div class="campaign-form">
    <el-form ref="formRef" :model="formData" :rules="rules" label-width="100px">
      <el-form-item label="活动名称" prop="name">
        <el-input v-model="formData.name" placeholder="请输入活动名称" />
      </el-form-item>

      <el-form-item label="活动类型" prop="type">
        <el-select v-model="formData.type" placeholder="请选择活动类型">
          <el-option label="线上推广" value="online" />
          <el-option label="线下活动" value="offline" />
          <el-option label="邮件营销" value="email" />
          <el-option label="社交媒体" value="social" />
        </el-select>
      </el-form-item>

      <el-form-item label="开始时间" prop="start_time">
        <el-date-picker
          v-model="formData.start_time"
          type="datetime"
          placeholder="选择开始时间"
          style="width: 100%"
        />
      </el-form-item>

      <el-form-item label="结束时间" prop="end_time">
        <el-date-picker
          v-model="formData.end_time"
          type="datetime"
          placeholder="选择结束时间"
          style="width: 100%"
        />
      </el-form-item>

      <el-form-item label="预算金额" prop="budget">
        <el-input-number v-model="formData.budget" :min="0" :precision="2" placeholder="请输入预算金额" />
      </el-form-item>

      <el-form-item label="活动描述" prop="description">
        <el-input v-model="formData.description" type="textarea" :rows="4" placeholder="请输入活动描述" />
      </el-form-item>

      <el-form-item label="目标客户" prop="target_customers">
        <el-select
          v-model="formData.target_customers"
          multiple
          placeholder="请选择目标客户"
        >
          <el-option
            v-for="customer in customers"
            :key="customer.id"
            :label="customer.name"
            :value="customer.id"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="状态" prop="status">
        <el-radio-group v-model="formData.status">
          <el-radio label="draft">草稿</el-radio>
          <el-radio label="active">进行中</el-radio>
          <el-radio label="paused">已暂停</el-radio>
          <el-radio label="completed">已完成</el-radio>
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
import { ref, reactive, onMounted } from 'vue';

const props = defineProps({
  modelValue: {
    type: Object,
    default: () => {}
  }
});

const emit = defineEmits(['submit', 'cancel']);

const formRef = ref(null);
const customers = ref([]);

const formData = reactive({
  name: '',
  type: 'online',
  start_time: null,
  end_time: null,
  budget: 0,
  description: '',
  target_customers: [],
  status: 'draft'
});

const rules = {
  name: [{ required: true, message: '请输入活动名称', trigger: 'blur' }],
  type: [{ required: true, message: '请选择活动类型', trigger: 'change' }],
  start_time: [{ required: true, message: '请选择开始时间', trigger: 'change' }],
  end_time: [{ required: true, message: '请选择结束时间', trigger: 'change' }],
  budget: [{ required: true, message: '请输入预算金额', trigger: 'blur' }],
  description: [{ required: true, message: '请输入活动描述', trigger: 'blur' }]
};

onMounted(() => {
  // TODO: 加载客户列表
  // loadCustomers();
});

function handleSubmit() {
  formRef.value.validate((valid) => {
    if (valid) {
      emit('submit', formData);
    }
  });
}
</script>

<style scoped>
.campaign-form {
  padding: 20px;
}
.form-actions {
  margin-top: 20px;
  text-align: right;
}
</style>
