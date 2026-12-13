<script>
export default { name: 'ChatRoom' };
</script>

<script setup>
// 同事私信：文字 + 图片，消息存泽众库；首版 3 秒短轮询取新消息（WebSocket 后置）。
import { ref } from 'vue';
import { useRoute } from 'vue-router';
import MHead from '@/components/mobile/MHead.vue';
import ChatComposer from '@/components/chat/ChatComposer.vue';
import ChatThread from '@/components/chat/ChatThread.vue';
import { fetchDm, sendDm } from '@/api/chat';
import { useActivatedLoad } from '@/composables/useActivatedLoad';
import { usePoll } from '@/composables/usePoll';
import { useChatStore } from '@/stores/chat';
import { lastId, mergeMessages } from '@/utils/chatModel';
import { notifyError } from '@/utils/notify';

const route = useRoute();
const chat = useChatStore();
// KeepAlive 里的实例共用全局 route，必须在 setup 时把对方姓名固定下来
const peer = String(route.params.peer || '');
const messages = ref([]);
const loading = ref(true);
const sending = ref(false);
const composer = ref(null);
const failed = ref('');

async function pull() {
  if (!peer) return;
  const after = lastId(messages.value);
  const j = await fetchDm(after ? { peer: peer, after } : { peer: peer });
  failed.value = '';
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
usePoll(pull, 3000);

async function onSend(p) {
  sending.value = true;
  try {
    const j = await sendDm({ to: peer, text: p.text, images: p.images });
    if (j.ok) {
      messages.value = mergeMessages(messages.value, [j.message]);
      composer.value && composer.value.reset();
    }
  } catch (e) {
    notifyError(e, '发送失败');
  } finally {
    sending.value = false;
  }
}
</script>

<template>
  <div class="m-page cr" data-m-page="chat-room" :data-chat-peer="peer">
    <MHead :title="peer" back />
    <div v-if="failed" class="cr-err" data-chat-error>{{ failed }}</div>
    <ChatThread :messages="messages" :loading="loading" empty-text="还没有消息，打个招呼吧" />
    <ChatComposer ref="composer" :sending="sending" placeholder="发消息…" @send="onSend" />
  </div>
</template>

<style scoped>
.cr :deep(.m-head) { border-bottom: 1px solid var(--zz-border); }
.cr-err { padding: var(--zz-space-8) var(--zz-space-16); font-size: var(--zz-fs-12); color: var(--zz-danger); background: #fff1f0; }
@media (min-width: 1024px) { .cr { max-width: 720px; margin: 0 auto; width: 100%; } }
</style>
