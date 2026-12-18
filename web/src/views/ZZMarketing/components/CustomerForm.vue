<template>
  <div class="customer-form">
    <el-form ref="formRef" :model="formData" :rules="rules" label-width="100px">
      <el-form-item label="客户名称" prop="name">
        <el-input v-model="formData.name" placeholder="请输入客户名称" />
      </el-form-item>

      <el-form-item label="联系人" prop="contact">
        <el-input v-model="formData.contact" placeholder="请输入联系人姓名" />
      </el-form-item>

      <el-form-item label="联系电话" prop="phone">
        <el-input v-model="formData.phone" placeholder="请输入联系电话" />
      </el-form-item>

      <el-form-item label="电子邮箱" prop="email">
        <el-input v-model="formData.email" type="email" placeholder="请输入电子邮箱" />
      </el-form-item>

      <el-form-item label="客户来源" prop="source">
        <el-select v-model="formData.source" placeholder="请选择客户来源">
          <el-option label="线上推广" value="online" />
          <el-option label="线下活动" value="offline" />
          <el-option label="老客户转介绍" value="referral" />
          <el-option label="展会" value="exhibition" />
          <el-option label="其他" value="other" />
        </el-select>
      </el-form-item>

      <el-form-item label="客户等级" prop="level">
        <el-select v-model="formData.level" placeholder="请选择客户等级">
          <el-option label="A级-重要客户" value="A" />
          <el-option label="B级-一般客户" value="B" />
          <el-option label="C级-潜在客户" value="C" />
          <el-option label="D级-意向客户" value="D" />
        </el-select>
      </el-form-item>

      <el-form-item label="行业" prop="industry">
        <el-input v-model="formData.industry" placeholder="请输入所属行业" />
      </el-form-item>

      <el-form-item label="备注" prop="remark">
        <el-input v-model="formData.remark" type="textarea" :rows="4" placeholder="请输入备注信息" />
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
  name: '',
  contact: '',
  phone: '',
  email: '',
  source: 'online',
  level: 'C',
  industry: '',
  remark: ''
});

const rules = {
  name: [{ required: true, message: '请输入客户名称', trigger: 'blur' }],
  contact: [{ required: true, message: '请输入联系人姓名', trigger: 'blur' }],
  phone: [
    { required: true, message: '请输入联系电话', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' }
  ],
  email: [
    { required: true, message: '请输入电子邮箱', trigger: 'blur' },
    { type: 'email', message: '请输入正确的邮箱格式', trigger: 'blur' }
  ]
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
.customer-form {
  padding: 20px;
}
.form-actions {
  margin-top: 20px;
  text-align: right;
}
</style>
