<script setup>
// 基础设置（s_basic）/ 单据设置（s_doc）：同一份设置树（/api/erp/settings/os），按页签拆成两个菜单页；表单由 adapters/osSettings.js 的 schema 驱动。
import { computed, onActivated, reactive, ref } from 'vue';
import { fetchOsSettings, saveOsSettings } from '@/api/osSettings';
import { OS_PAGES, OS_TABS, OS_WRITE_PERMS, buildPatch, changedPaths, flattenSettings, validateOs } from '@/api/adapters/osSettings';
import { useAuthStore } from '@/stores/auth';
import { notifyError, notifySuccess } from '@/utils/notify';

const props = defineProps({ kind: { type: String, required: true } });
const P = OS_PAGES[props.kind];
const auth = useAuthStore();
const canWrite = computed(() => OS_WRITE_PERMS.some((p) => auth.can(p)));
const tabs = P.tabs.map((id) => ({ id, title: OS_TABS[id].title, fields: OS_TABS[id].fields }));
const active = ref(tabs[0].id);
const form = reactive({});
const errors = reactive({});
const loading = ref(false);
const saving = ref(false);
const loadError = ref('');
let baseline = {};

const current = computed(() => tabs.find((t) => t.id === active.value));
const dirtyPaths = computed(() => changedPaths(baseline, { ...form }));
const dirtyCount = computed(() => dirtyPaths.value.length);

async function load() {
  loading.value = true;
  loadError.value = '';
  try {
    const tree = await fetchOsSettings();
    const flat = flattenSettings(tree, P.tabs);
    Object.keys(form).forEach((k) => delete form[k]);
    Object.assign(form, JSON.parse(JSON.stringify(flat)));
    baseline = JSON.parse(JSON.stringify(flat));
  } catch (e) {
    loadError.value = e.message;
  } finally {
    loading.value = false;
  }
}

async function onSave() {
  const v = validateOs(form);
  Object.keys(errors).forEach((k) => delete errors[k]);
  Object.assign(errors, v.errors);
  if (!v.ok) return;
  const paths = dirtyPaths.value;
  if (!paths.length) return;
  saving.value = true;
  try {
    const tree = await saveOsSettings(buildPatch(form, paths));
    const flat = flattenSettings(tree, P.tabs);
    Object.assign(form, JSON.parse(JSON.stringify(flat)));
    baseline = JSON.parse(JSON.stringify(flat));
    notifySuccess(`${P.title}已保存`);
  } catch (e) {
    notifyError(e);
  } finally {
    saving.value = false;
  }
}

onActivated(load);
</script>

<template>
  <div class="zz-page os" :data-os-page="props.kind">
    <h2 class="zz-page-title">{{ P.title }}</h2>
    <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" class="os-alert" />
    <el-alert v-else-if="!canWrite" title="您的岗位没有修改权限，只能查看" type="info" show-icon :closable="false" class="os-alert" />

    <el-tabs v-model="active" class="os-tabs" data-os-tabs>
      <el-tab-pane v-for="t in tabs" :key="t.id" :label="t.title" :name="t.id" :data-os-tab="t.id" />
    </el-tabs>

    <el-form v-if="current" v-loading="loading" class="os-form" label-position="top" @submit.prevent>
      <template v-for="(f, i) in current.fields" :key="f.path || `s${i}`">
        <h3 v-if="f.type === 'section'" class="os-sec">{{ f.title }}</h3>
        <el-form-item v-else :label="f.label" :error="errors[f.path]" :data-os-field="f.path">
          <el-radio-group v-if="f.type === 'radio'" v-model="form[f.path]" :disabled="!canWrite" class="os-radio">
            <el-radio v-for="o in f.options" :key="o.v" :value="o.v">{{ o.t }}</el-radio>
          </el-radio-group>
          <el-select v-else-if="f.type === 'select'" v-model="form[f.path]" :disabled="!canWrite" class="os-ctl">
            <el-option v-for="o in f.options" :key="o.v" :label="o.t" :value="o.v" />
          </el-select>
          <el-switch
            v-else-if="f.type === 'toggle'"
            v-model="form[f.path]"
            :disabled="!canWrite"
            :active-text="f.on"
            :inactive-text="f.off"
          />
          <el-checkbox-group v-else-if="f.type === 'checks'" v-model="form[f.path]" :disabled="!canWrite">
            <el-checkbox v-for="o in f.options" :key="o.v" :value="o.v">{{ o.t }}</el-checkbox>
          </el-checkbox-group>
          <span v-else-if="f.type === 'number'" class="os-num">
            <el-input-number v-model="form[f.path]" :min="0" :max="3650" :precision="0" :controls="false" :disabled="!canWrite" inputmode="numeric" />
            <span class="os-unit">{{ f.unit }}</span>
          </span>
          <el-input v-else-if="f.type === 'text'" v-model="form[f.path]" :type="f.long ? 'textarea' : 'text'" :rows="3" maxlength="200" :disabled="!canWrite" class="os-ctl" />
          <p v-if="f.hint" class="os-hint">{{ f.hint }}</p>
        </el-form-item>
      </template>
    </el-form>

    <div class="os-bar">
      <el-button type="primary" :loading="saving" :disabled="!canWrite || !dirtyCount" data-os-save @click="onSave">保存{{ dirtyCount ? `（${dirtyCount} 项改动）` : '' }}</el-button>
      <el-button :disabled="saving || loading" @click="load">放弃改动 / 刷新</el-button>
    </div>
  </div>
</template>

<style scoped>
.os { max-width: 760px; }
.os-alert { margin-bottom: var(--zz-space-12); }
.os-sec { margin: var(--zz-space-16) 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.os-radio { display: flex; flex-wrap: wrap; row-gap: var(--zz-space-4); }
.os-ctl { width: 100%; max-width: 420px; }
.os-num { display: inline-flex; align-items: center; gap: var(--zz-space-8); }
.os-unit { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.os-hint { margin: var(--zz-space-4) 0 0; width: 100%; color: var(--zz-text-secondary); font-size: var(--zz-fs-12); line-height: 1.5; }
.os-bar { position: sticky; bottom: 0; display: flex; gap: var(--zz-space-8); padding: var(--zz-space-12) 0; background: #fff; }
</style>
