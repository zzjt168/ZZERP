<script setup>
import { computed, reactive, ref } from 'vue';
import { useHotkeys } from '@/composables/useHotkeys';
import { notifyError, notifySuccess } from '@/utils/notify';
import { saveArchive } from '@/api/archives';
import { blankArchive, archiveKind, validateArchive, visibleFields } from '@/api/adapters/archive';
import { useAuthStore } from '@/stores/auth';

const props = defineProps({
  kind: { type: String, default: 'warehouse' },
  rows: { type: Array, default: () => [] },
  canWrite: Boolean,
});
const emit = defineEmits(['saved']);

const visible = ref(false);
const saving = ref(false);
const K = archiveKind(props.kind);
const form = reactive(blankArchive(K.key));
const errors = reactive({});
// createOnly（群发短信）：创建后不能再改，再打开只看
// locked：来自别处的只读行（条码管理里的商品档案条码）
const locked = ref(false);
const readonly = computed(() => !props.canWrite || locked.value || (!!K.createOnly && !!form.id));
const auth = useAuthStore();
// 只读汇总（品牌 / 价格等级…）的弹窗里 form:false 的字段也要能看；可编辑档案里 form:false 的（如当前余额）不出现
const formFields = computed(() => visibleFields(K.key, auth.canViewCost).filter((f) => f.form !== false || readonly.value));

function open(row) {
  const blank = blankArchive(K.key);
  const target = row ? { ...blank, id: row.id, ...Object.fromEntries(K.fields.map(f => [f.prop, row[f.prop]])) } : blank;
  Object.assign(form, target);
  locked.value = !!(row && row.locked);
  Object.keys(errors).forEach(k => errors[k] = '');
  visible.value = true;
}

async function submit() {
  if (saving.value || readonly.value) return;
  const v = validateArchive(form, K.key, props.rows);
  Object.assign(errors, v.errors);
  if (!v.ok) return;
  saving.value = true;
  try {
    await saveArchive(form, K.key);
    notifySuccess(form.id ? '已保存' : '已新增');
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
  <el-dialog
    v-model="visible"
    :title="form.id ? (readonly ? `${K.title}详情` : `编辑${K.title}`) : `新增${K.title}`"
    width="560px"
    class="zz-dlg"
    destroy-on-close
    append-to-body
  >
    <el-form label-width="84px" @submit.prevent>
      <div class="pf-grid">
        <el-form-item
          v-for="field in formFields"
          :key="field.prop"
          :label="field.label"
          :required="field.required"
          :error="errors[field.prop]"
          :class="{ span2: field.span === 2 || field.type === 'textarea' }"
        >
          <el-input
            v-if="field.type === 'text'"
            v-model="form[field.prop]"
            :maxlength="100"
            :disabled="readonly"
            :placeholder="field.required ? '必填' : ''"
          />
          <el-input
            v-else-if="field.type === 'textarea'"
            v-model="form[field.prop]"
            type="textarea"
            :rows="2"
            :maxlength="200"
            :disabled="readonly"
          />
          <el-select
            v-else-if="field.type === 'select'"
            v-model="form[field.prop]"
            :disabled="readonly"
            :placeholder="field.required ? '请选择' : ''"
            style="width: 100%"
          >
            <el-option
              v-for="opt in field.options"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
          <el-input-number
            v-else-if="field.type === 'int'"
            v-model="form[field.prop]"
            :controls="false"
            :precision="0"
            style="width: 100%"
            :disabled="readonly"
          />
          <el-input-number
            v-else-if="field.type === 'money'"
            v-model="form[field.prop]"
            :controls="false"
            :precision="2"
            inputmode="decimal"
            style="width: 100%"
            :disabled="readonly"
          />
          <el-date-picker
            v-else-if="field.type === 'date'"
            v-model="form[field.prop]"
            type="date"
            value-format="YYYY-MM-DD"
            :disabled="readonly"
            placeholder="请选择日期"
            style="width: 100%"
          />
        </el-form-item>
      </div>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">{{ readonly ? '关闭' : '取消' }}</el-button>
      <el-button v-if="!readonly" type="primary" :loading="saving" @click="submit">保存</el-button>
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
