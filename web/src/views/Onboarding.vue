<script setup>
// 新手入门（svc_guide / smart_onboard / smart_help 同一页）：四步（建档案 → 录期初 → 做业务 → 看报表）逐项引导，
// 「去办理」直达新版对应页，「我已完成」手动勾选（自动检测到数据会自动点亮）。
defineOptions({ name: 'SvcGuide' });
import { computed, onActivated, ref } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessageBox } from 'element-plus';
import { fetchOnboarding, markOnboarding } from '@/api/smart';
import { CORE_FLOW_HELP, ONBOARDING_STATS, resolveGoto } from '@/api/adapters/smartOps';
import { flatMenuItems } from '@/config/menu';
import { notifyError, notifySuccess } from '@/utils/notify';

const router = useRouter();
const guide = ref(null);
const loading = ref(false);
const loadError = ref('');
const stepId = ref('');
const taskId = ref('');
const marking = ref(false);

const step = computed(() => (guide.value ? guide.value.steps.find((s) => s.id === stepId.value) || guide.value.steps[0] : null));
const task = computed(() => (step.value ? step.value.tasks.find((t) => t.id === taskId.value) || step.value.tasks[0] : null));
const menuIndex = computed(() => new Map(flatMenuItems().map((i) => [i.id, i])));

function pickTask() {
  if (!step.value) return;
  if (!step.value.tasks.some((t) => t.id === taskId.value)) {
    const open = step.value.tasks.find((t) => !t.done);
    taskId.value = (open || step.value.tasks[0] || {}).id || '';
  }
}

async function load() {
  loading.value = true;
  loadError.value = '';
  try {
    guide.value = await fetchOnboarding();
    if (!stepId.value) stepId.value = guide.value.currentStep;
    pickTask();
  } catch (e) {
    loadError.value = e.message;
  } finally {
    loading.value = false;
  }
}

function selectStep(id) {
  stepId.value = id;
  taskId.value = '';
  pickTask();
}

function onGo() {
  const t = resolveGoto(task.value && task.value.goto);
  if (!t) return;
  if (t.kind === 'help') {
    ElMessageBox.alert(`<div style="line-height:1.8">${CORE_FLOW_HELP.join('<br/>')}</div>`, '业务闭环精髓（必记）', { dangerouslyUseHTMLString: true, confirmButtonText: '知道了' }).catch(() => {});
    return;
  }
  const item = menuIndex.value.get(t.id);
  if (!item) return notifyError(new Error('该入口暂不可用'));
  router.push(item.path);
}

async function onMark() {
  if (!task.value || marking.value) return;
  marking.value = true;
  const wasDone = task.value.done;
  try {
    await markOnboarding(task.value.taskKey, !wasDone);
    await load();
    notifySuccess(wasDone ? '已取消标记' : '已记为完成');
  } catch (e) {
    notifyError(e);
  } finally {
    marking.value = false;
  }
}

onActivated(load);
</script>

<template>
  <div class="zz-page ob" data-onboarding>
    <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
    <div v-loading="loading">
      <template v-if="guide">
        <div class="ob-hd">
          <div>
            <h2 class="zz-page-title">{{ guide.title }}</h2>
            <p class="zz-page-hint">{{ guide.thesis }}</p>
          </div>
          <div class="ob-pct" data-onboarding-pct><b>{{ guide.progress.pct }}%</b><small>总进度 {{ guide.progress.done }}/{{ guide.progress.total }}</small></div>
        </div>

        <div class="ob-steps" role="tablist">
          <button v-for="(s, i) in guide.steps" :key="s.id" type="button" class="ob-step" :class="{ 'is-on': step && s.id === step.id, 'is-done': s.complete }" role="tab" :data-ob-step="s.id" @click="selectStep(s.id)">
            <span class="n">{{ i + 1 }}</span><span class="t">{{ s.title }}</span><span class="p">{{ s.doneCount }}/{{ s.taskCount }}</span>
          </button>
        </div>

        <div class="ob-iron"><span v-for="r in guide.ironRules" :key="r">{{ r }}</span></div>

        <div v-if="step" class="ob-card" data-onboarding-step>
          <div class="ob-st">第 {{ guide.steps.findIndex((s) => s.id === step.id) + 1 }} 步 · {{ step.title }}</div>
          <p class="ob-blurb">{{ step.blurb }}</p>
          <div class="ob-tabs">
            <button v-for="t in step.tasks" :key="t.id" type="button" class="ob-tab" :class="{ 'is-on': task && t.id === task.id, 'is-done': t.done }" :data-ob-task="t.id" @click="taskId = t.id">{{ t.title }}{{ t.done ? ' ✓' : '' }}</button>
          </div>
          <div v-if="task" class="ob-task">
            <h4 class="ob-th">{{ task.title }}</h4>
            <p class="ob-why"><strong>为什么要做：</strong>{{ task.desc }}</p>
            <div class="ob-actions">
              <el-button type="primary" data-ob-go @click="onGo">去新增 / 去办理</el-button>
              <el-button :loading="marking" data-ob-mark @click="onMark">{{ task.done ? '取消完成标记' : '我已完成' }}</el-button>
            </div>
            <p class="ob-meta" data-ob-meta>{{ task.autoDone ? '系统已检测到相关数据 ✓' : task.manualDone ? '你已手动勾选完成' : '完成后点「我已完成」，或做完业务后自动点亮' }}</p>
          </div>
        </div>

        <div class="ob-card">
          <h4 class="ob-th">账套现状（自动检测）</h4>
          <div class="ob-stats">
            <div v-for="[k, label] in ONBOARDING_STATS" :key="k" class="ob-stat"><b>{{ guide.counts[k] || 0 }}</b><span>{{ label }}</span></div>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.ob { max-width: 880px; }
.ob-hd { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--zz-space-12); }
.ob-pct { display: flex; flex-direction: column; align-items: flex-end; }
.ob-pct b { font-size: var(--zz-fs-16); }
.ob-pct small { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.ob-steps { display: flex; gap: var(--zz-space-8); overflow-x: auto; padding-bottom: var(--zz-space-4); }
.ob-step { flex: 1 0 auto; display: flex; align-items: center; gap: var(--zz-space-8); padding: 0 var(--zz-space-12); height: 40px; border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; font-size: var(--zz-fs-14); cursor: pointer; }
.ob-step .n { width: 20px; height: 20px; line-height: 20px; border-radius: 50%; background: var(--zz-muted-bg, #eef1f5); text-align: center; font-size: var(--zz-fs-12); }
.ob-step .p { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.ob-step.is-on { border-color: var(--el-color-primary); color: var(--el-color-primary); }
.ob-step.is-done .n { background: var(--zz-success-bg); color: var(--zz-success-text); }
.ob-iron { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); margin: var(--zz-space-12) 0; }
.ob-iron span { padding: 2px 10px; border-radius: 12px; background: var(--zz-warn-bg); color: var(--zz-warn-text); font-size: var(--zz-fs-12); }
.ob-card { margin-bottom: var(--zz-space-12); padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; }
.ob-st { font-size: var(--zz-fs-14); font-weight: 600; }
.ob-blurb { margin: var(--zz-space-4) 0 var(--zz-space-12); color: var(--zz-text-secondary); font-size: var(--zz-fs-12); line-height: 1.6; }
.ob-tabs { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); margin-bottom: var(--zz-space-12); }
.ob-tab { height: 30px; padding: 0 var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 15px; background: #fff; font-size: var(--zz-fs-14); cursor: pointer; }
.ob-tab.is-on { border-color: var(--el-color-primary); color: var(--el-color-primary); }
.ob-tab.is-done { color: var(--zz-success-text); }
.ob-th { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.ob-why { margin: 0 0 var(--zz-space-12); font-size: var(--zz-fs-14); line-height: 1.7; }
.ob-actions { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); }
.ob-meta { margin: var(--zz-space-8) 0 0; color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.ob-stats { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--zz-space-8); }
.ob-stat { display: flex; flex-direction: column; padding: var(--zz-space-8) var(--zz-space-12); border-radius: 6px; background: var(--zz-muted-bg, #f5f7fa); }
.ob-stat b { font-size: var(--zz-fs-16); font-variant-numeric: tabular-nums; }
.ob-stat span { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
@media (min-width: 1024px) { .ob-stats { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
</style>
