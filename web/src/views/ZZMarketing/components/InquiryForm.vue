<template>
  <div class="inquiry-form">
    <el-form ref="formRef" :model="formData" :rules="rules" label-width="100px">
      <el-form-item label="询盘编号" prop="inquiry_no">
        <el-input v-model="formData.inquiry_no" placeholder="自动生成" disabled />
      </el-form-item>

      <el-form-item label="客户名称" prop="customer_id">
        <el-select
          v-model="formData.customer_id"
          placeholder="请选择客户"
          filterable
        >
          <el-option
            v-for="customer in customers"
            :key="customer.id"
            :label="customer.name"
            :value="customer.id"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="询盘日期" prop="inquiry_date">
        <el-date-picker
          v-model="formData.inquiry_date"
          type="date"
          placeholder="选择询盘日期"
          style="width: 100%"
        />
      </el-form-item>

      <el-form-item label="询盘产品" prop="products">
        <el-input v-model="formData.products" type="textarea" :rows="3" placeholder="请输入询盘产品名称" />
      </el-form-item>

      <el-form-item label="数量需求" prop="quantity">
        <el-input-number v-model="formData.quantity" :min="1" placeholder="请输入数量" />
      </el-form-item>

      <el-form-item label="期望单价" prop="unit_price">
        <el-input-number v-model="formData.unit_price" :min="0" :precision="2" placeholder="请输入期望单价" />
      </el-form-item>

      <el-form-item label="交货期要求" prop="delivery_period">
        <el-input v-model="formData.delivery_period" placeholder="请输入期望交货期" />
      </el-form-item>

      <el-form-item label="付款方式" prop="payment_terms">
        <el-select v-model="formData.payment_terms" placeholder="请选择付款方式">
          <el-option label="TT 预付" value="tt_advance" />
          <el-option label="TT 30天" value="tt_30d" />
          <el-option label="LC 即期" value="lc_at_sight" />
          <el-option label="DP 付款交单" value="dp" />
          <el-option label="DA 承兑交单" value="da" />
        </el-select>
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
  inquiry_no: '',
  customer_id: null,
  inquiry_date: new Date(),
  products: '',
  quantity: 1,
  unit_price: 0,
  delivery_period: '',
  payment_terms: 'tt_advance',
  remark: ''
});

const rules = {
  customer_id: [{ required: true, message: '请选择客户', trigger: 'change' }],
  inquiry_date: [{ required: true, message: '请选择询盘日期', trigger: 'change' }],
  products: [{ required: true, message: '请输入询盘产品', trigger: 'blur' }],
  quantity: [{ required: true, message: '请输入数量', trigger: 'blur' }],
  unit_price: [{ required: true, message: '请输入期望单价', trigger: 'blur' }],
  delivery_period: [{ required: true, message: '请输入交货期要求', trigger: 'blur' }],
  payment_terms: [{ required: true, message: '请选择付款方式', trigger: 'change' }]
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
.inquiry-form {
  padding: 20px;
}
.form-actions {
  margin-top: 20px;
  text-align: right;
}
</style>
