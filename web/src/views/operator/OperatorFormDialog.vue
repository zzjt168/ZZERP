<script setup>
// 操作员新增 / 编辑：基本资料 + 所属角色 + 账号级权限开关。角色决定岗位权限（岗位分权另在「岗位权限」里改）。
// 保存走 POST /api/erp/operators（账号为键 upsert）；启停 / 重置密码 / 删除各走自己的接口，在弹窗底部。
import { computed, reactive, ref } from 'vue';
import { useHotkeys } from '@/composables/useHotkeys';
import { notifyError, notifySuccess } from '@/utils/notify';
import { confirmAction } from '@/utils/confirmAction';
import { deleteOperator, resetOperatorPassword, saveOperator } from '@/api/operators';
import {
  OTHER_DOCS_OPTIONS,
  WH_SCOPE_OPTIONS,
  blankOperator,
  formFromRow,
  validateOperator,
} from '@/api/adapters/operator';

const props = defineProps({
  roleOptions: { type: Array, default: () => [] },
  /** 全部操作员（校验账号 / 姓名重复） */
  rows: { type: Array, default: () => [] },
  canWrite: Boolean,
});
const emit = defineEmits(['saved', 'edit-post']);

const visible = ref(false);
const saving = ref(false);
const busy = ref(false);
const form = reactive(blankOperator());
const original = ref(null);
const errors = reactive({ account: '', name: '', roleCode: '' });
const readonly = computed(() => !props.canWrite);
const isOwnership = computed(() => !!original.value && original.value.isOwnership);
const canDelete = computed(() => !!original.value && original.value.canDelete && props.canWrite);

function open(row, roleCode = '') {
  original.value = row || null;
  Object.assign(form, row ? formFromRow(row) : blankOperator(roleCode || (props.roleOptions[0] && props.roleOptions[0].value) || ''));
  form.perms = { ...form.perms };
  Object.assign(errors, { account: '', name: '', roleCode: '' });
  visible.value = true;
}

async function submit() {
  if (saving.value || readonly.value) return;
  const v = validateOperator(form, props.rows);
  Object.assign(errors, v.errors);
  if (!v.ok) return;
  saving.value = true;
  try {
    await saveOperator(form);
    notifySuccess(form.isNew ? `已新增操作员「${form.name.trim()}」` : '已保存');
    visible.value = false;
    emit('saved');
  } catch (e) {
    notifyError(e, '保存失败');
  } finally {
    saving.value = false;
  }
}

async function onReset() {
  const acc = form.account;
  if (!(await confirmAction({ title: '重置密码', message: `将「${acc}」密码重置为系统默认口令？`, confirmText: '重置' }))) return;
  busy.value = true;
  try {
    const r = await resetOperatorPassword(acc);
    await confirmAction({
      title: '密码已重置',
      message: `「${r.name || acc}」的默认口令：${r.password || ''}\n请通知本人登录后尽快修改。`,
      confirmText: '知道了',
    });
  } catch (e) {
    notifyError(e, '重置失败');
  } finally {
    busy.value = false;
  }
}

async function onDelete() {
  const acc = form.account;
  const ok = await confirmAction({
    title: '删除操作员',
    message: `确认删除操作员「${form.name || acc}」？\n账号：${acc}\n删除后无法用此账号登录。`,
    confirmText: '删除',
    danger: true,
  });
  if (!ok) return;
  busy.value = true;
  try {
    await deleteOperator(acc);
    notifySuccess(`已删除：${form.name || acc}`);
    visible.value = false;
    emit('saved');
  } catch (e) {
    notifyError(e, '删除失败');
  } finally {
    busy.value = false;
  }
}

useHotkeys({ F2: () => submit() }, { modal: true, when: visible });

defineExpose({ open });
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="form.isNew ? '新增操作员' : readonly ? '操作员详情' : '编辑操作员'"
    width="640px"
    class="zz-dlg"
    destroy-on-close
    append-to-body
  >
    <el-form label-width="96px" @submit.prevent>
      <div class="pf-grid">
        <el-form-item label="登录账号" required :error="errors.account">
          <el-input v-model="form.account" maxlength="64" :disabled="readonly || !form.isNew" placeholder="与管家婆一致：组名 + 数字 / 手机 / 英文" />
        </el-form-item>
        <el-form-item label="姓名" required :error="errors.name">
          <el-input v-model="form.name" maxlength="40" :disabled="readonly" />
        </el-form-item>
        <el-form-item label="所属角色" required :error="errors.roleCode">
          <el-select v-model="form.roleCode" :disabled="readonly" placeholder="选择角色" style="width: 100%">
            <el-option v-for="o in roleOptions" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="手机">
          <el-input v-model="form.mobile" maxlength="40" inputmode="tel" :disabled="readonly" />
        </el-form-item>
        <el-form-item label="默认仓库">
          <el-input v-model="form.warehouse" maxlength="40" :disabled="readonly" />
        </el-form-item>
        <el-form-item label="绑定业务员">
          <el-input v-model="form.bindSalesperson" maxlength="40" :disabled="readonly" placeholder="默认同姓名" />
        </el-form-item>
        <el-form-item label="入职日期">
          <el-date-picker v-model="form.joinDate" type="date" value-format="YYYY-MM-DD" :disabled="readonly" style="width: 100%" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="form.enabled" :disabled="readonly" active-text="启用" inactive-text="停用" />
        </el-form-item>
        <el-form-item label="备注" class="span2">
          <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="100" :disabled="readonly" />
        </el-form-item>
      </div>

      <h4 class="of-sub">账号权限（只管这个账号，不影响同岗其他人）</h4>
      <div class="pf-grid">
        <el-form-item label="查看成本价"><el-switch v-model="form.perms.costView" :disabled="readonly" data-testid="perm-cost" /></el-form-item>
        <el-form-item label="查看销售价"><el-switch v-model="form.perms.salesPriceView" :disabled="readonly" data-testid="perm-price" /></el-form-item>
        <el-form-item label="改客户信用"><el-switch v-model="form.perms.creditEdit" :disabled="readonly" data-testid="perm-credit" /></el-form-item>
        <el-form-item label="他人制单据">
          <el-select v-model="form.perms.otherDocs" :disabled="readonly" style="width: 100%" data-testid="perm-other-docs">
            <el-option v-for="o in OTHER_DOCS_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="仓库权限">
          <el-select v-model="form.perms.whScope" :disabled="readonly" style="width: 100%" data-testid="perm-wh">
            <el-option v-for="o in WH_SCOPE_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
      </div>
      <p v-if="isOwnership" class="of-hint">所有权帐号：账号权限恒为全开，不可删除。</p>
    </el-form>

    <template #footer>
      <div class="of-foot">
        <span v-if="!form.isNew && canWrite" class="of-danger">
          <el-button class="zz-op" plain :disabled="busy" @click="onReset">重置密码</el-button>
          <el-button v-if="canDelete" class="zz-op" plain type="danger" :disabled="busy" @click="onDelete">删除</el-button>
        </span>
        <span class="of-main">
          <el-button v-if="form.roleCode && !form.isNew" class="zz-op" plain type="primary" @click="emit('edit-post', form.roleCode)">岗位权限</el-button>
          <el-button @click="visible = false">{{ readonly ? '关闭' : '取消' }}</el-button>
          <el-button v-if="!readonly" type="primary" :loading="saving" @click="submit">保存 (F2)</el-button>
        </span>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.pf-grid { display: grid; grid-template-columns: 1fr 1fr; column-gap: 16px; }
.pf-grid .span2 { grid-column: span 2; }
.of-sub { margin: var(--zz-space-8) 0; font-size: var(--zz-fs-14); font-weight: 600; }
.of-hint { margin: 0; font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.of-foot { display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-8); flex-wrap: wrap; }
.of-main { display: inline-flex; align-items: center; gap: var(--zz-space-8); margin-left: auto; }
.of-danger { display: inline-flex; gap: var(--zz-space-8); }
@media (max-width: 1023.98px) {
  .pf-grid .span2 { grid-column: auto; }
}
</style>
