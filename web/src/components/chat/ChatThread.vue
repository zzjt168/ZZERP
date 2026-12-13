<script setup>
// 微信式气泡列表：自己靠右绿底、别人靠左白底；相隔 5 分钟以上插时间条；图片点开大图。
import { computed, nextTick, ref, watch } from 'vue';
import { chatImgSrc } from '@/api/chat';
import { avatarChar, decorate, fmtChatTime } from '@/utils/chatModel';

const props = defineProps({
  messages: { type: Array, default: () => [] },
  /** 显示发言人姓名（汇报频道） */
  names: Boolean,
  loading: Boolean,
  emptyText: { type: String, default: '还没有消息' },
});

const rows = computed(() => decorate(props.messages, { names: props.names }));
const box = ref(null);
const preview = ref('');

function nearBottom() {
  const el = box.value;
  return !el || el.scrollHeight - el.scrollTop - el.clientHeight < 120;
}
function toBottom() {
  nextTick(() => {
    if (box.value) box.value.scrollTop = box.value.scrollHeight;
  });
}
let first = true;
watch(
  () => props.messages.length,
  (n, o) => {
    const grew = n > (o || 0);
    const lastMine = props.messages.length && props.messages[props.messages.length - 1].mine;
    if (first || (grew && (lastMine || nearBottom()))) toBottom();
    if (n) first = false;
  },
  { flush: 'pre' },
);
defineExpose({ toBottom });
</script>

<template>
  <div ref="box" class="ct" data-chat-thread>
    <div v-if="!messages.length" class="ct-empty">{{ loading ? '加载中…' : emptyText }}</div>
    <template v-for="m in rows" :key="m.id">
      <div v-if="m.showTime" class="ct-time">{{ fmtChatTime(m.at) }}</div>
      <div class="ct-row" :class="{ 'is-mine': m.mine }" data-chat-bubble :data-mine="m.mine ? 1 : 0">
        <span class="ct-ava" :class="{ 'is-mine': m.mine }">{{ avatarChar(m.sender) }}</span>
        <div class="ct-col">
          <div v-if="m.showName" class="ct-name">
            {{ m.sender }}<em v-if="m.scope === 'dept'">仅本部门</em>
          </div>
          <div v-else-if="m.scope === 'dept' && m.mine" class="ct-name is-mine"><em>仅本部门可见</em></div>
          <div v-if="m.text" class="ct-bubble">{{ m.text }}</div>
          <div v-if="m.images && m.images.length" class="ct-imgs" :class="{ 'is-one': m.images.length === 1 }">
            <img
              v-for="im in m.images"
              :key="im.id"
              :src="chatImgSrc(im.url)"
              alt="图片"
              loading="lazy"
              data-chat-img
              @click="preview = chatImgSrc(im.url)"
              @load="nearBottom() && toBottom()"
            />
          </div>
        </div>
      </div>
    </template>
    <div v-if="preview" class="ct-pv" data-chat-preview @click="preview = ''">
      <img :src="preview" alt="大图" />
    </div>
  </div>
</template>

<style scoped>
.ct { flex: 1; min-height: 0; overflow-y: auto; -webkit-overflow-scrolling: touch; padding: var(--zz-space-8) var(--zz-space-12) var(--zz-space-16); background: #ededed; }
.ct-empty { padding: 56px 0; text-align: center; font-size: var(--zz-fs-14); color: var(--zz-text-secondary); }
.ct-time { margin: var(--zz-space-12) 0 var(--zz-space-8); text-align: center; font-size: var(--zz-fs-12); color: #9a9a9a; }
.ct-row { display: flex; align-items: flex-start; gap: var(--zz-space-8); margin-bottom: var(--zz-space-12); }
.ct-row.is-mine { flex-direction: row-reverse; }
.ct-ava { flex-shrink: 0; width: 36px; height: 36px; display: inline-flex; align-items: center; justify-content: center; font-size: var(--zz-fs-14); font-weight: 600; color: #fff; background: var(--zz-m-hero); border-radius: 4px; }
.ct-ava.is-mine { background: var(--zz-m-accent); }
.ct-col { min-width: 0; max-width: calc(100% - 96px); display: flex; flex-direction: column; align-items: flex-start; gap: var(--zz-space-4); }
.ct-row.is-mine .ct-col { align-items: flex-end; }
.ct-name { font-size: var(--zz-fs-12); color: #8c8c8c; }
.ct-name em { margin-left: var(--zz-space-4); padding: 0 var(--zz-space-4); font-style: normal; color: #d48806; background: #fff7e6; border-radius: 2px; }
.ct-name.is-mine em { margin: 0; }
.ct-bubble { position: relative; padding: var(--zz-space-8) var(--zz-space-12); font-size: var(--zz-fs-14); line-height: 1.5; color: var(--zz-text); background: #fff; border-radius: 4px; white-space: pre-wrap; word-break: break-word; }
.ct-row.is-mine .ct-bubble { background: #95ec69; }
.ct-imgs { display: grid; grid-template-columns: repeat(3, 86px); gap: var(--zz-space-4); }
.ct-imgs.is-one { grid-template-columns: auto; }
.ct-imgs img { width: 86px; height: 86px; object-fit: cover; background: #ddd; border-radius: 4px; cursor: zoom-in; }
.ct-imgs.is-one img { width: auto; height: auto; max-width: 200px; max-height: 240px; }
.ct-pv { position: fixed; inset: 0; z-index: 3000; display: flex; align-items: center; justify-content: center; background: rgba(0, 0, 0, 0.88); }
.ct-pv img { max-width: 100%; max-height: 100%; object-fit: contain; }
</style>
