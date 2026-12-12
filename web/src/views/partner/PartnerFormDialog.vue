<script setup>
import { computed, reactive, ref } from 'vue';
import { useHotkeys } from '@/composables/useHotkeys';
import { notifyError, notifySuccess } from '@/utils/notify';
import { savePartner } from '@/api/partners';
import { blankPartner, partnerPage, validatePartner } from '@/api/adapters/partner';

const props = defineProps({
  kind: { type: String, default: 'customer' },
  /** 全部往来单位（客户 + 供应商），用来在保存前挡同名 */
  book: { type: Array, default: () => [] },
  canWrite: Boolean,
});
const emit = defineEmits(['saved']);

const visible = ref(false);
const saving = ref(false);
const P = partnerPage(props.kind);
const form = reactive(blankPartner(P.kind));
const errors = reactive({ name: '', phone: '' });
const readonly = computed(() => !props.canWrite);

function open(row) {
  Object.assign(form, blankPartner(P.kind), row ? { id: row.id, name: row.name, kind: row.kind, contact: row.contact, phone: row.phone, note: row.note } : {});
  errors.name = '';
  errors.phone = '';
  visible.value = true;
}

async function submit() {
  if (saving.value || readonly.value) return;
  const v = validatePartner(form, props.book, P.label);
  errors.name = v.errors.name;
  errors.phone = v.errors.phone;
  if (!v.ok) return;
  saving.value = true;
  try {
    await savePartner(form);
    notifySuccess(form.id ? '已保存' : `已新增${P.label}「${form.name.trim()}」`);
    visible.value = false;
    emit('saved');
  } catch (e) {
    notifyError(e, '保存失败');
  } finally {
    saving.value = false;
  }
}

useHotkeys({ F2: () => submit() }, { modal: true, when: visible });

defineExpose({ open });
</script>

<template>
  <el-dialog v-model="visible" :title="form.id ? (readonly ? `${P.label}详情` : `编辑${P.label}`) : `新增${P.label}`" width="560px" class="zz-dlg" destroy-on-close append-to-body>
    <el-form label-width="84px" @submit.prevent>
      <div class="pf-grid">
        <el-form-item :label="`${P.label}名称`" required :error="errors.name" class="span2">
          <el-input v-model="form.name" maxlength="100" :disabled="readonly" :placeholder="`与开单时选择的${P.label}名称一致`" />
        </el-form-item>
        <el-form-item label="联系人"><el-input v-model="form.contact" maxlength="40" :disabled="readonly" /></el-form-item>
        <el-form-item label="电话" :error="errors.phone">
          <el-input v-model="form.phone" maxlength="40" inputmode="tel" :disabled="readonly" />
        </el-form-item>
        <el-form-item label="类型" class="span2">
          <el-radio-group v-model="form.kind" :disabled="readonly">
            <el-radio v-for="o in P.kindOptions" :key="o.value" :value="o.value">{{ o.label }}</el-radio>
          </el-radio-group>
        </el-form-item>
      </div>
      <el-form-item label="备注"><el-input v-model="form.note" type="textarea" :rows="2" maxlength="200" :disabled="readonly" /></el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">{{ readonly ? '关闭' : '取消' }}</el-button>
      <el-button v-if="!readonly" type="primary" :loading="saving" @click="submit">保存 (F2)</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.pf-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  column-gap: 16px;
}
.pf-grid .span2 { grid-column: span 2; }
@media (max-width: 1023.98px) {
  .pf-grid .span2 { grid-column: auto; }
}
</style>
