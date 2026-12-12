<script setup>
import { computed, reactive, ref } from 'vue';
import { useHotkeys } from '@/composables/useHotkeys';
import { notifyError, notifySuccess } from '@/utils/notify';
import { saveCategory } from '@/api/partnerCategories';
import { blankCategory, categoryKind, validateCategory, parentOptions } from '@/api/adapters/partnerCategory';

const props = defineProps({
  kind: { type: String, required: true },
  rows: { type: Array, default: () => [] },
  canWrite: Boolean
});
const emit = defineEmits(['saved']);

const visible = ref(false);
const saving = ref(false);
const K = categoryKind(props.kind);
const form = reactive({});
const errors = reactive({});

function open(row, parentId) {
  Object.assign(form, row ? { id: row.id, name: row.name, parentId: row.parentId || '', system: !!row.system } : { ...blankCategory(parentId || ''), system: false });
  Object.keys(errors).forEach(k => errors[k] = '');
  visible.value = true;
}

const readonly = computed(() => !props.canWrite);

const title = computed(() => {
  if (readonly.value) return `${K.title}详情`;
  if (form.id) return `编辑${K.title}`;
  if (form.parentId) return '新增下级分类';
  return '新增一级分类';
});

async function submit() {
  if (saving.value || readonly.value) return;
  const v = validateCategory(form, props.rows);
  Object.assign(errors, v.errors);
  if (!v.ok) return;
  saving.value = true;
  try {
    await saveCategory(form, props.kind);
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
    :title="title"
    width="480px"
    class="zz-dlg"
    destroy-on-close
    append-to-body
  >
    <el-form label-width="84px" @submit.prevent>
      <el-form-item label="分类名称" required :error="errors.name">
        <el-input
          v-model="form.name"
          :disabled="readonly || !!(form.id && form.system)"
          placeholder="必填"
        />
      </el-form-item>
      <el-form-item label="上级分类" :error="errors.parentId">
        <el-select
          v-model="form.parentId"
          clearable
          placeholder="不选 = 一级分类"
          style="width: 100%"
        >
          <el-option
            v-for="opt in parentOptions(rows, form.id)"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">{{ readonly ? '关闭' : '取消' }}</el-button>
      <el-button v-if="!readonly" type="primary" :loading="saving" @click="submit">保存 (F2)</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
</style>
