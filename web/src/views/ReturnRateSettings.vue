<script setup>
// 退换货率设置：默认退换货率 % / 预警阈值 % / 备注（销售侧退换货预警用）。读 GET、写 POST /api/erp/settings/return_rate。
defineOptions({ name: 'ReturnRate' });
import { computed, onActivated, reactive, ref } from 'vue';
import { fetchReturnRate, saveReturnRate } from '@/api/returnRate';
import { RETURN_RATE_DEFAULTS, RETURN_RATE_PAGE as P, RETURN_RATE_WRITE_PERMS, validateReturnRate } from '@/api/adapters/returnRate';
import { useAuthStore } from '@/stores/auth';
import { notifyError, notifySuccess } from '@/utils/notify';

const auth = useAuthStore();
const canWrite = computed(() => RETURN_RATE_WRITE_PERMS.some((p) => auth.can(p)));
const form = reactive({ ...RETURN_RATE_DEFAULTS });
const errors = reactive({ defaultRate: '', warnRate: '' });
const loading = ref(false);
const saving = ref(false);
const loadError = ref('');
let baseline = JSON.stringify(RETURN_RATE_DEFAULTS);
const dirty = computed(() => JSON.stringify({ defaultRate: form.defaultRate, warnRate: form.warnRate, note: form.note }) !== baseline);

async function load() {
  loading.value = true;
  loadError.value = '';
  try {
    const d = await fetchReturnRate();
    Object.assign(form, d);
    baseline = JSON.stringify(d);
  } catch (e) {
    loadError.value = e.message;
  } finally {
    loading.value = false;
  }
}

async function onSave() {
  const v = validateReturnRate(form);
  errors.defaultRate = v.errors.defaultRate;
  errors.warnRate = v.errors.warnRate;
  if (!v.ok) return;
  saving.value = true;
  try {
    const d = await saveReturnRate(form);
    Object.assign(form, d);
    baseline = JSON.stringify(d);
    notifySuccess('已保存');
  } catch (e) {
    notifyError(e);
  } finally {
    saving.value = false;
  }
}

onActivated(load);
</script>

<template>
  <div class="zz-page rr">
    <h2 class="zz-page-title">{{ P.title }}</h2>
    <p class="zz-page-hint">用于销售侧退换货预警：退换货率超过「预警阈值」时提醒（百分比，0 ~ 100）。</p>
    <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" class="rr-alert" />
    <el-alert v-else-if="!canWrite" title="您的岗位没有修改权限，只能查看" type="info" show-icon :closable="false" class="rr-alert" />
    <el-form v-loading="loading" class="rr-form" label-position="top" @submit.prevent>
      <el-form-item label="默认退换货率 %" :error="errors.defaultRate" data-field="defaultRate">
        <el-input-number v-model="form.defaultRate" :min="0" :max="100" :precision="2" :controls="false" :disabled="!canWrite" inputmode="decimal" style="width: 100%" />
      </el-form-item>
      <el-form-item label="预警阈值 %" :error="errors.warnRate" data-field="warnRate">
        <el-input-number v-model="form.warnRate" :min="0" :max="100" :precision="2" :controls="false" :disabled="!canWrite" inputmode="decimal" style="width: 100%" />
      </el-form-item>
      <el-form-item label="备注">
        <el-input v-model="form.note" type="textarea" :rows="3" maxlength="200" show-word-limit :disabled="!canWrite" />
      </el-form-item>
      <el-button type="primary" :loading="saving" :disabled="!canWrite || !dirty" @click="onSave">保存</el-button>
    </el-form>
  </div>
</template>

<style scoped>
.rr { max-width: 560px; }
.rr-alert { margin-bottom: var(--zz-space-12); }
.rr-form { margin-top: var(--zz-space-12); }
</style>
