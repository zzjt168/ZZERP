<script setup>
// 我的待办：待我批 / 我发起的 / 消息 三段；点审批看详情并通过 / 驳回；＋发起审批（请假 / 报销 / 用章）。与手机待办同接口。
defineOptions({ name: 'SmartTodo' });
import { computed, onActivated, reactive, ref } from 'vue';
import { Plus, Refresh } from '@element-plus/icons-vue';
import StatusTag from '@/components/StatusTag.vue';
import { useIsWide } from '@/composables/useIsWide';
import { createApproval, decideApproval, fetchApproval, fetchTodoFeed, markNotificationRead } from '@/api/smart';
import { APPROVE_KINDS, TODO_SEGS, approvalExtra, blankApprove, validateApprove } from '@/api/adapters/smartOps';
import { fmtDate } from '@/utils';
import { useAuthStore } from '@/stores/auth';
import { notifyError, notifySuccess } from '@/utils/notify';

const wide = useIsWide();
const auth = useAuthStore();
const seg = ref('pending');
const feed = ref({ pending: [], mine: [], msg: [], unread: 0 });
const loading = ref(false);
const loadError = ref('');

const rows = computed(() => feed.value[seg.value] || []);
const segDef = computed(() => TODO_SEGS.find((s) => s.id === seg.value));
const counts = computed(() => ({ pending: feed.value.pending.length, mine: feed.value.mine.length, msg: feed.value.unread }));
const tone = (st) => (st === 'approved' || st === 'done' ? 'success' : st === 'rejected' ? 'muted' : 'warn');

async function load() {
  loading.value = true;
  loadError.value = '';
  try {
    feed.value = await fetchTodoFeed();
  } catch (e) {
    loadError.value = e.message;
  } finally {
    loading.value = false;
  }
}

/* 详情 / 审批 */
const detailOpen = ref(false);
const detail = ref(null);
const detailLoading = ref(false);
const note = ref('');
const deciding = ref(false);
// 后端不允许审批自己发起的单据，别在详情里露出会被拒绝的按钮
const isOwn = computed(() => !!detail.value && detail.value.applicant === auth.user);
const canDecideNow = computed(() => !!detail.value && detail.value.canDecide && !isOwn.value);

async function openApproval(id) {
  detailOpen.value = true;
  detail.value = null;
  note.value = '';
  detailLoading.value = true;
  try {
    detail.value = await fetchApproval(id);
  } catch (e) {
    notifyError(e);
    detailOpen.value = false;
  } finally {
    detailLoading.value = false;
  }
}

async function onOpenMsg(n) {
  try {
    if (!n.read) await markNotificationRead(n.id);
  } catch (_) { /* 标已读失败不影响查看 */ }
  if (n.refId) await openApproval(n.refId);
  else load();
}

async function decide(ok) {
  if (deciding.value || !detail.value) return;
  deciding.value = true;
  try {
    await decideApproval(detail.value.id, ok, note.value.trim());
    notifySuccess(ok ? '已通过' : '已驳回');
    detailOpen.value = false;
    await load();
  } catch (e) {
    notifyError(e);
  } finally {
    deciding.value = false;
  }
}

/* 发起审批 */
const newOpen = ref(false);
const form = reactive(blankApprove(''));
const errors = reactive({});
const submitting = ref(false);

function openNew() {
  Object.assign(form, blankApprove(fmtDate(new Date())));
  Object.keys(errors).forEach((k) => delete errors[k]);
  newOpen.value = true;
}

async function submitNew() {
  const v = validateApprove(form);
  Object.keys(errors).forEach((k) => delete errors[k]);
  Object.assign(errors, v.errors);
  if (!v.ok || submitting.value) return;
  submitting.value = true;
  try {
    const a = await createApproval(form);
    notifySuccess(`已提交，单号 #${a.id}`);
    newOpen.value = false;
    seg.value = 'mine';
    await load();
  } catch (e) {
    notifyError(e);
  } finally {
    submitting.value = false;
  }
}

onActivated(load);
</script>

<template>
  <div class="zz-page td" data-smart-todo>
    <div class="td-hd">
      <div>
        <h2 class="zz-page-title">我的待办</h2>
        <p class="zz-page-hint">与手机待办同源 · 审批 / 我发起 / 消息</p>
      </div>
      <div class="td-tools">
        <el-button :icon="Refresh" :loading="loading" data-todo-refresh @click="load">刷新</el-button>
        <el-button type="primary" :icon="Plus" data-todo-new @click="openNew">发起审批</el-button>
      </div>
    </div>

    <div class="td-seg" role="tablist">
      <button v-for="s in TODO_SEGS" :key="s.id" type="button" class="td-segb" :class="{ 'is-on': seg === s.id }" role="tab" :data-todo-seg="s.id" @click="seg = s.id">
        {{ s.label }}<i v-if="counts[s.id]" class="td-badge">{{ counts[s.id] }}</i>
      </button>
    </div>

    <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" class="td-alert" />

    <div v-loading="loading" class="td-list" data-todo-list>
      <template v-if="seg === 'msg'">
        <button v-for="n in rows" :key="n.id" type="button" class="td-item" :data-todo-msg="n.id" @click="onOpenMsg(n)">
          <div class="t"><i v-if="!n.read" class="td-dot" />{{ n.title }}</div>
          <div class="m">{{ n.body }}<br />{{ n.createdAt }}</div>
        </button>
      </template>
      <template v-else>
        <button v-for="a in rows" :key="a.id" type="button" class="td-item" :data-todo-approval="a.id" @click="openApproval(a.id)">
          <div class="t">{{ a.kindLabel }} · {{ a.title }} <StatusTag :label="a.statusLabel" :tone="tone(a.status)" /></div>
          <div class="m">{{ a.applicant }} · {{ a.createdAt }}</div>
        </button>
      </template>
      <div v-if="!rows.length && !loading" class="td-empty" data-todo-empty>{{ segDef.empty }}</div>
    </div>

    <el-dialog v-model="detailOpen" :title="detail ? `#${detail.id} · ${detail.kindLabel}` : '审批详情'" :width="wide ? '560px' : undefined" :fullscreen="!wide" append-to-body destroy-on-close>
      <div v-loading="detailLoading" data-todo-detail>
        <template v-if="detail">
          <p class="td-title"><strong>{{ detail.title }}</strong> <StatusTag :label="detail.statusLabel" :tone="tone(detail.status)" /></p>
          <p class="m">申请人：{{ detail.applicant }} · {{ detail.createdAt }}</p>
          <p v-for="(l, i) in approvalExtra(detail)" :key="i" class="td-extra">{{ l }}</p>
          <p v-if="detail.status === 'pending' && isOwn" class="m" data-todo-own>这是你自己发起的单据，不能自己审批；请等其他有审批权限的人处理。</p>
          <el-input v-if="canDecideNow" v-model="note" placeholder="审批意见（可选）" maxlength="200" class="td-note" data-todo-note />
        </template>
      </div>
      <template #footer>
        <el-button @click="detailOpen = false">关闭</el-button>
        <template v-if="canDecideNow">
          <el-button :loading="deciding" data-todo-reject @click="decide(false)">驳回</el-button>
          <el-button type="primary" :loading="deciding" data-todo-approve @click="decide(true)">通过</el-button>
        </template>
      </template>
    </el-dialog>

    <el-dialog v-model="newOpen" title="发起审批" :width="wide ? '520px' : undefined" :fullscreen="!wide" append-to-body destroy-on-close :close-on-click-modal="false">
      <el-form label-position="top" data-todo-form @submit.prevent>
        <el-form-item label="类型">
          <el-select v-model="form.kind" data-todo-kind style="width: 100%">
            <el-option v-for="k in APPROVE_KINDS" :key="k.value" :label="k.label" :value="k.value" />
          </el-select>
        </el-form-item>
        <template v-if="form.kind === 'leave'">
          <el-form-item label="开始日期" :error="errors.start"><el-date-picker v-model="form.start" type="date" value-format="YYYY-MM-DD" :clearable="false" style="width: 100%" /></el-form-item>
          <el-form-item label="结束日期" :error="errors.end"><el-date-picker v-model="form.end" type="date" value-format="YYYY-MM-DD" :clearable="false" style="width: 100%" /></el-form-item>
        </template>
        <template v-else-if="form.kind === 'expense'">
          <el-form-item label="类别" :error="errors.category"><el-input v-model="form.category" /></el-form-item>
          <el-form-item label="金额" :error="errors.amount"><el-input-number v-model="form.amount" :min="0" :precision="2" :controls="false" inputmode="decimal" style="width: 100%" data-todo-amount /></el-form-item>
        </template>
        <template v-else>
          <el-form-item label="用章公司 / 章名" :error="errors.company"><el-input v-model="form.company" placeholder="如：海南润邦电子有限公司" /></el-form-item>
          <el-form-item label="文件说明" :error="errors.file"><el-input v-model="form.file" placeholder="合同名称" /></el-form-item>
        </template>
        <el-form-item :label="form.kind === 'expense' ? '说明' : '事由'" :error="errors.reason"><el-input v-model="form.reason" type="textarea" :rows="3" maxlength="300" data-todo-reason /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="newOpen = false">取消</el-button>
        <el-button type="primary" :loading="submitting" data-todo-submit @click="submitNew">提交审批</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.td { max-width: 880px; }
.td-hd { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: var(--zz-space-12); }
.td-tools { display: flex; gap: var(--zz-space-8); }
.td-seg { display: flex; gap: var(--zz-space-8); margin-bottom: var(--zz-space-12); }
.td-segb { position: relative; height: 32px; padding: 0 var(--zz-space-16); border: 1px solid var(--zz-border); border-radius: 16px; background: #fff; font-size: var(--zz-fs-14); cursor: pointer; }
.td-segb.is-on { border-color: var(--el-color-primary); color: var(--el-color-primary); background: var(--el-color-primary-light-9); }
.td-badge { margin-left: 6px; padding: 0 6px; border-radius: 8px; background: var(--el-color-danger); color: #fff; font-size: var(--zz-fs-12); font-style: normal; }
.td-alert { margin-bottom: var(--zz-space-12); }
.td-list { display: flex; flex-direction: column; gap: var(--zz-space-8); min-height: 80px; }
.td-item { padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; text-align: left; cursor: pointer; }
.td-item .t { font-size: var(--zz-fs-14); font-weight: 500; }
.td-item .m, .m { margin-top: var(--zz-space-4); color: var(--zz-text-secondary); font-size: var(--zz-fs-12); line-height: 1.6; }
.td-dot { display: inline-block; width: 8px; height: 8px; margin-right: 6px; border-radius: 50%; background: var(--el-color-danger); }
.td-empty { padding: var(--zz-space-24) 0; text-align: center; color: var(--zz-text-secondary); font-size: var(--zz-fs-14); }
.td-title { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); }
.td-extra { margin: 0 0 var(--zz-space-4); font-size: var(--zz-fs-14); line-height: 1.7; }
.td-note { margin-top: var(--zz-space-12); }
</style>
