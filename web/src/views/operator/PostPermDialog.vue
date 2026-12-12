<script setup>
// 岗位分权矩阵：按模块分组，每行「模块开关 + 功能芯片」。红 = 已放权。
// 保存即覆盖该岗位权限，该岗位全体操作员立即生效（后端 /api/erp/posts/{code}/permissions）。
import { computed, ref } from 'vue';
import { fetchPostPerms, savePostPerms } from '@/api/operators';
import { heldOfMatrix, postSaveConfirm, rowModuleOn, setPerm, setRowAll } from '@/api/adapters/operator';
import { confirmAction } from '@/utils/confirmAction';
import { useHotkeys } from '@/composables/useHotkeys';
import { notifyError, notifySuccess } from '@/utils/notify';

const props = defineProps({
  /** 该岗位的人数，用于保存前提示影响面 */
  memberCountOf: { type: Function, default: () => 0 },
});
const emit = defineEmits(['saved']);

const visible = ref(false);
const loading = ref(false);
const saving = ref(false);
const loadError = ref('');
const matrix = ref(null);
const canEdit = computed(() => !!matrix.value && matrix.value.canManage);
const heldCount = computed(() => (matrix.value ? heldOfMatrix(matrix.value.groups).length : 0));

async function open(post) {
  visible.value = true;
  loading.value = true;
  loadError.value = '';
  matrix.value = null;
  try {
    matrix.value = await fetchPostPerms(post);
  } catch (e) {
    loadError.value = e.message;
  } finally {
    loading.value = false;
  }
}

const toggleChip = (f) => {
  if (canEdit.value) setPerm(matrix.value.groups, f.perm, !f.on);
};
const toggleModule = (row) => {
  if (canEdit.value) setRowAll(matrix.value.groups, row, !rowModuleOn(row));
};

async function submit() {
  if (saving.value || !canEdit.value) return;
  const m = matrix.value;
  const ok = await confirmAction({
    title: '保存岗位权限',
    message: postSaveConfirm(m.label, props.memberCountOf(m.post)),
    confirmText: '保存',
  });
  if (!ok) return;
  saving.value = true;
  try {
    await savePostPerms(m.post, heldOfMatrix(m.groups));
    notifySuccess(`岗位权限已保存 · ${m.label}`);
    visible.value = false;
    emit('saved', m.post);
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
    :title="matrix ? `岗位权限 · ${matrix.label}` : '岗位权限'"
    width="760px"
    class="zz-dlg"
    destroy-on-close
    append-to-body
  >
    <div v-loading="loading" class="pp">
      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
      <template v-if="matrix">
        <p v-if="matrix.blurb" class="pp-note">{{ matrix.blurb }}</p>
        <p class="pp-note">
          {{ matrix.overridden ? '已有自定义覆盖' : '当前为岗位默认模板' }}。红色 = 已放权，点功能切换，点「开 / 关」整行一起亮灭；保存后该岗位全体立即生效。
          <template v-if="!canEdit">（只读：仅老板岗可改岗位权限）</template>
        </p>
        <section v-for="g in matrix.groups" :key="g.group" class="pp-group" data-testid="pp-group">
          <h4 class="pp-gh">{{ g.group }}</h4>
          <div v-for="row in g.rows" :key="row.name" class="pp-row">
            <span class="pp-name">{{ row.name }}</span>
            <button
              type="button"
              class="pp-mod"
              :class="{ on: rowModuleOn(row) }"
              :disabled="!canEdit || !row.funcs.length"
              :aria-pressed="rowModuleOn(row)"
              @click="toggleModule(row)"
            >{{ rowModuleOn(row) ? '开' : '关' }}</button>
            <span class="pp-funcs">
              <button
                v-for="f in row.funcs"
                :key="f.perm"
                type="button"
                class="pp-chip"
                :class="{ on: f.on }"
                :disabled="!canEdit"
                :aria-pressed="f.on"
                :data-perm="f.perm"
                @click="toggleChip(f)"
              >{{ f.label }}</button>
              <em v-if="!row.funcs.length" class="pp-none">—</em>
            </span>
          </div>
        </section>
      </template>
    </div>
    <template #footer>
      <span v-if="matrix" class="pp-count">已放权 {{ heldCount }} 项权限</span>
      <el-button @click="visible = false">{{ canEdit ? '取消' : '关闭' }}</el-button>
      <el-button v-if="canEdit" type="primary" :loading="saving" @click="submit">保存 (F2)</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.pp { min-height: 120px; max-height: 60vh; overflow: auto; }
.pp-note { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.pp-gh { margin: var(--zz-space-12) 0 var(--zz-space-4); font-size: var(--zz-fs-14); font-weight: 600; }
.pp-row { display: grid; grid-template-columns: 120px 48px 1fr; align-items: center; gap: var(--zz-space-8); padding: var(--zz-space-4) 0; border-bottom: 1px solid var(--zz-border); }
.pp-name { font-size: var(--zz-fs-14); }
.pp-funcs { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); }
.pp-none { color: var(--zz-text-secondary); font-style: normal; }
.pp-chip,
.pp-mod {
  position: relative;
  min-height: 28px;
  padding: 0 var(--zz-space-12);
  font-size: var(--zz-fs-13);
  color: var(--zz-text-secondary);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 4px;
  cursor: pointer;
  touch-action: manipulation;
}
.pp-chip::after,
.pp-mod::after { content: ''; position: absolute; inset: -6px -2px; }
.pp-chip.on,
.pp-mod.on { color: var(--zz-danger); border-color: var(--zz-danger); background: #fff5f5; }
.pp-chip:disabled,
.pp-mod:disabled { cursor: default; opacity: 0.85; }
.pp-count { float: left; line-height: 32px; font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
@media (max-width: 1023.98px) {
  .pp { max-height: 65vh; }
  .pp-row { grid-template-columns: 1fr 48px; row-gap: var(--zz-space-8); }
  .pp-row .pp-funcs { grid-column: 1 / -1; }
  .pp-chip,
  .pp-mod { min-height: var(--zz-btn-h); }
}
</style>
