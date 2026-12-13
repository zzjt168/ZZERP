<script>
export default { name: 'ChatReport' };
</script>

<script setup>
// 今日汇报频道：每人可发当日工作汇报（文字 + 图），全员可见或仅本部门可见；可翻看前几天。首版 5 秒短轮询。
import { computed, ref } from 'vue';
import { ArrowLeft, ArrowRight } from '@element-plus/icons-vue';
import MHead from '@/components/mobile/MHead.vue';
import ChatComposer from '@/components/chat/ChatComposer.vue';
import ChatThread from '@/components/chat/ChatThread.vue';
import { fetchReports, postReport } from '@/api/chat';
import { useActivatedLoad } from '@/composables/useActivatedLoad';
import { usePoll } from '@/composables/usePoll';
import { useChatStore } from '@/stores/chat';
import { dayLabel, lastId, mergeMessages, shiftDate } from '@/utils/chatModel';
import { notifyError } from '@/utils/notify';

const chat = useChatStore();
const day = ref('');
const today = ref('');
const messages = ref([]);
const reporters = ref(0);
const minePosted = ref(false);
const loading = ref(true);
const sending = ref(false);
const scope = ref('all');
const composer = ref(null);
const failed = ref('');

const isToday = computed(() => !day.value || day.value === today.value);

async function pull(reset = false) {
  if (reset) messages.value = [];
  const after = lastId(messages.value);
  const params = {};
  if (day.value) params.date = day.value;
  if (after) params.after = after;
  const j = await fetchReports(params);
  failed.value = '';
  today.value = j.today;
  if (!day.value) day.value = j.date;
  reporters.value = j.reporters;
  minePosted.value = j.mine_posted;
  if (j.messages && j.messages.length) {
    messages.value = mergeMessages(messages.value, j.messages);
    chat.refresh();
  }
}
async function first() {
  try {
    await pull();
  } catch (e) {
    failed.value = e.message || '加载失败';
  } finally {
    loading.value = false;
  }
}
useActivatedLoad(first);
usePoll(() => (isToday.value ? pull() : null), 5000);

async function go(n) {
  const next = shiftDate(day.value, n);
  if (next > today.value) return;
  day.value = next;
  loading.value = true;
  try {
    await pull(true);
  } catch (e) {
    failed.value = e.message || '加载失败';
  } finally {
    loading.value = false;
  }
}

async function onSend(p) {
  sending.value = true;
  try {
    const j = await postReport({ text: p.text, images: p.images, scope: scope.value, date: day.value || undefined });
    if (j.ok) {
      messages.value = mergeMessages(messages.value, [j.message]);
      composer.value && composer.value.reset();
      await pull();
    }
  } catch (e) {
    notifyError(e, '发送失败');
  } finally {
    sending.value = false;
  }
}
</script>

<template>
  <div class="m-page cr" data-m-page="chat-report" data-chat-report>
    <MHead title="今日汇报" back />
    <div class="cr-day" data-chat-day>
      <button type="button" class="m-icon-btn" aria-label="前一天" data-chat-prev @click="go(-1)"><el-icon><ArrowLeft /></el-icon></button>
      <span class="cr-d">
        <b>{{ day ? dayLabel(day, today) : '' }}</b>
        <i>{{ day }}　{{ reporters }} 人已汇报</i>
      </span>
      <button type="button" class="m-icon-btn" aria-label="后一天" data-chat-next :disabled="isToday" @click="go(1)"><el-icon><ArrowRight /></el-icon></button>
    </div>
    <div v-if="failed" class="cr-err" data-chat-error>{{ failed }}</div>
    <ChatThread :messages="messages" :loading="loading" names empty-text="这天还没有人汇报" />
    <ChatComposer ref="composer" :sending="sending" :placeholder="minePosted ? '补充今天的工作汇报…' : '写今天的工作汇报…'" @send="onSend">
      <span>可见范围</span>
      <span class="m-seg" data-chat-scope>
        <button type="button" :class="{ 'is-on': scope === 'all' }" data-scope="all" @click="scope = 'all'">全员</button>
        <button type="button" :class="{ 'is-on': scope === 'dept' }" data-scope="dept" @click="scope = 'dept'">本部门</button>
      </span>
      <span v-if="!isToday" class="cr-back">补报 {{ day }}</span>
    </ChatComposer>
  </div>
</template>

<style scoped>
.cr :deep(.m-head) { border-bottom: 1px solid var(--zz-border); }
.cr-day { flex-shrink: 0; display: flex; align-items: center; justify-content: space-between; padding: 0 var(--zz-space-8); min-height: 48px; background: #fff; border-bottom: 1px solid #f0f0f0; }
.cr-d { display: flex; flex-direction: column; align-items: center; line-height: 1.3; }
.cr-d b { font-size: var(--zz-fs-14); }
.cr-d i { font-style: normal; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.cr-day .m-icon-btn:disabled { color: #d0d0d0; cursor: not-allowed; }
.cr-err { padding: var(--zz-space-8) var(--zz-space-16); font-size: var(--zz-fs-12); color: var(--zz-danger); background: #fff1f0; }
.cr-back { margin-left: auto; color: #d48806; }
@media (min-width: 1024px) { .cr { max-width: 720px; margin: 0 auto; width: 100%; } }
</style>
