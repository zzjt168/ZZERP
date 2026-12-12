<script setup>
import { reactive, ref } from 'vue';
import { useHotkeys } from '@/composables/useHotkeys';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fetchProduct, saveProduct } from '@/api/products';

defineProps({ categories: { type: Array, default: () => [] } });
const emit = defineEmits(['saved']);

const visible = ref(false);
const saving = ref(false);
const loading = ref(false);
const formEl = ref(null);

const blank = () => ({
  id: 0,
  code: '',
  name: '',
  unit: 'PCS',
  category: '',
  costPrice: 0,
  salePrice: 0,
  tradePrice: 0,
  barcode: '',
  brand: '',
  spec: '',
  model: '',
  supplier: '',
  note: '',
  disabled: false,
  useMultiUnit: false,
});
const form = reactive(blank());

const priceRule = { type: 'number', min: 0, message: '不能为负数', trigger: 'blur' };
const rules = {
  code: [{ required: true, message: '请输入商品编号', trigger: 'blur' }],
  name: [{ required: true, message: '请输入商品名称', trigger: 'blur' }],
  unit: [{ required: true, message: '请输入单位', trigger: 'blur' }],
  costPrice: [priceRule],
  salePrice: [priceRule],
  tradePrice: [priceRule],
};

async function open(id) {
  Object.assign(form, blank());
  delete form.forceDupName;
  delete form.forceDupBarcode;
  visible.value = true;
  if (id) {
    loading.value = true;
    try {
      Object.assign(form, await fetchProduct(id));
    } catch (e) {
      notifyError(e);
      visible.value = false;
    } finally {
      loading.value = false;
    }
  }
  formEl.value && formEl.value.clearValidate();
}

async function submit() {
  if (saving.value) return;
  try {
    await formEl.value.validate();
  } catch (_) {
    return;
  }
  saving.value = true;
  try {
    for (;;) {
      try {
        await saveProduct(form);
        break;
      } catch (e) {
        // 后端重名/重条码需二次确认：need_confirm 字段带回类型
        if (e.needConfirm !== 'dup_name' && e.needConfirm !== 'dup_barcode') throw e;
        if (!(await confirmAction({ title: '请确认', message: e.message, confirmText: '仍要保存' }))) return;
        if (e.needConfirm === 'dup_name') form.forceDupName = true;
        else form.forceDupBarcode = true;
      }
    }
    notifySuccess('已保存');
    visible.value = false;
    emit('saved');
  } catch (e) {
    notifyError(e, '保存失败');
  } finally {
    saving.value = false;
  }
}

// 弹窗显示期间 F2 = 保存（压在页面快捷键之上）；Esc 由 el-dialog 自带
useHotkeys({ F2: () => submit() }, { modal: true, when: visible });

defineExpose({ open });
</script>

<template>
  <el-dialog v-model="visible" :title="form.id ? '编辑商品' : '新增商品'" width="640px" class="zz-dlg" destroy-on-close append-to-body>
    <el-form ref="formEl" v-loading="loading" :model="form" :rules="rules" label-width="84px">
      <div class="pf-grid">
        <el-form-item label="商品编号" prop="code"><el-input v-model="form.code" maxlength="60" /></el-form-item>
        <el-form-item label="商品名称" prop="name"><el-input v-model="form.name" maxlength="200" /></el-form-item>
        <el-form-item label="分类" prop="category">
          <el-tree-select
            v-model="form.category"
            :data="categories"
            node-key="label"
            :props="{ label: 'label', children: 'children' }"
            check-strictly
            filterable
            clearable
            placeholder="选择分类"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="单位" prop="unit"><el-input v-model="form.unit" maxlength="20" /></el-form-item>
        <el-form-item label="采购价" prop="costPrice">
          <el-input-number v-model="form.costPrice" :min="0" :precision="4" :controls="false" inputmode="decimal" style="width: 100%" />
        </el-form-item>
        <el-form-item label="销售价" prop="salePrice">
          <el-input-number v-model="form.salePrice" :min="0" :precision="4" :controls="false" inputmode="decimal" style="width: 100%" />
        </el-form-item>
        <el-form-item label="批发价" prop="tradePrice">
          <el-input-number v-model="form.tradePrice" :min="0" :precision="4" :controls="false" inputmode="decimal" style="width: 100%" />
        </el-form-item>
        <el-form-item label="条码"><el-input v-model="form.barcode" /></el-form-item>
        <el-form-item label="品牌"><el-input v-model="form.brand" /></el-form-item>
        <el-form-item label="规格"><el-input v-model="form.spec" /></el-form-item>
        <el-form-item label="型号"><el-input v-model="form.model" /></el-form-item>
        <el-form-item label="供应商"><el-input v-model="form.supplier" /></el-form-item>
      </div>
      <el-form-item label="备注"><el-input v-model="form.note" type="textarea" :rows="2" /></el-form-item>
      <el-form-item label="状态"><el-switch v-model="form.disabled" active-text="停用" inactive-text="启用" /></el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="submit">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.pf-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  column-gap: 16px;
}
</style>
