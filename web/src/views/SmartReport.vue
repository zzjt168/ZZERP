<script setup>
// 工作汇报：每日汇报（每行一条）+ 我的提交记录，与手机同接口，进入人效原料；只写泽众本地。
defineOptions({ name: 'SmartReport' });
import { onActivated, reactive, ref } from 'vue';
import { Delete, Plus } from '@element-plus/icons-vue';
import { fetchMyReports, submitReport } from '@/api/smart';
import { blankReport, validateReport } from '@/api/adapters/smartOps';
import { fmtDate } from '@/utils';
import { notifyError, notifySuccess } from '@/utils/notify';

const form = reactive(blankReport(''));
const mine = ref([]);
const mineLoading = ref(false);
const saving = ref(false);
const msg = ref('');
const err = ref('');

async function loadMine() {
  mineLoading.value = true;
  try {
    mine.value = await fetchMyReports();
  } catch (_) {
    mine.value = [];
  } finally {
    mineLoading.value = false;
  }
}

function reset() {
  Object.assign(form, blankReport(fmtDate(new Date())));
}

async function onSubmit() {
  msg.value = '';
  err.value = '';
  const v = validateReport(form);
  if (!v.ok) {
    err.value = v.error;
    return;
  }
  saving.value = true;
  try {
    const file = await submitReport(form);
    msg.value = `已提交：${file || 'OK'}`;
    notifySuccess('汇报已提交');
    reset();
    await loadMine();
  } catch (e) {
    err.value = e.message || '提交失败';
    notifyError(e);
  } finally {
    saving.value = false;
  }
}

onActivated(() => {
  if (!form.date) reset();
  loadMine();
});
</script>

<template>
  <div class="zz-page sr" data-smart-report>
    <h2 class="zz-page-title">工作汇报</h2>
    <p class="zz-page-hint">每日汇报 · 与手机同接口，进入人效原料</p>
    <div class="sr-grid">
      <div class="sr-card">
        <el-form label-position="top" @submit.prevent>
          <el-form-item label="日期"><el-date-picker v-model="form.date" type="date" value-format="YYYY-MM-DD" :clearable="false" style="width: 100%" data-report-date /></el-form-item>
          <el-form-item label="今日工作（每行一条）">
            <div class="sr-items">
              <div v-for="(_, i) in form.items" :key="i" class="sr-row">
                <el-input v-model="form.items[i]" placeholder="工作内容…" :data-report-item="i" />
                <el-button :icon="Delete" text type="danger" aria-label="删除这一条" :disabled="form.items.length <= 1" @click="form.items.splice(i, 1)" />
              </div>
              <el-button :icon="Plus" data-report-add @click="form.items.push('')">加一条</el-button>
            </div>
          </el-form-item>
          <el-form-item label="补充说明"><el-input v-model="form.extra" type="textarea" :rows="3" maxlength="500" data-report-extra /></el-form-item>
          <el-button type="primary" :loading="saving" class="sr-submit" data-report-submit @click="onSubmit">提交汇报</el-button>
          <p v-if="msg" class="sr-ok" data-report-msg>{{ msg }}</p>
          <p v-if="err" class="sr-err" data-report-err>{{ err }}</p>
        </el-form>
      </div>
      <div class="sr-card">
        <h4 class="sr-h">我的提交记录</h4>
        <div v-loading="mineLoading" data-report-mine>
          <div v-for="f in mine" :key="f.name" class="sr-file"><div class="t">{{ f.name }}</div><div class="m">{{ f.mtime }}</div></div>
          <div v-if="!mine.length && !mineLoading" class="sr-empty">还没有提交记录</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sr { max-width: 1000px; }
.sr-grid { display: grid; grid-template-columns: 1fr; gap: var(--zz-space-12); }
.sr-card { padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; min-width: 0; }
.sr-h { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.sr-items { display: flex; flex-direction: column; gap: var(--zz-space-8); width: 100%; align-items: flex-start; }
.sr-row { display: flex; gap: var(--zz-space-8); width: 100%; }
.sr-submit { width: 100%; }
.sr-ok { margin: var(--zz-space-8) 0 0; color: var(--zz-success-text); font-size: var(--zz-fs-12); }
.sr-err { margin: var(--zz-space-8) 0 0; color: var(--zz-danger); font-size: var(--zz-fs-12); }
.sr-file { padding: var(--zz-space-8) 0; border-top: 1px solid var(--zz-border); }
.sr-file:first-child { border-top: 0; }
.sr-file .t { font-size: var(--zz-fs-14); }
.sr-file .m { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.sr-empty { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
@media (min-width: 1024px) { .sr-grid { grid-template-columns: 1fr 1fr; align-items: start; } }
</style>
