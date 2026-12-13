<script>
export default { name: 'ChatHome' };
</script>

<script setup>
// 沟通首页（窄屏底栏「沟通」）：置顶「今日汇报」频道 + 同事列表（按最近会话排序、带未读红点）。
import { computed, ref } from 'vue';
import { useRouter } from 'vue-router';
import { Document, Search } from '@element-plus/icons-vue';
import MHead from '@/components/mobile/MHead.vue';
import { fetchContacts } from '@/api/chat';
import { useActivatedLoad } from '@/composables/useActivatedLoad';
import { usePoll } from '@/composables/usePoll';
import { useChatStore } from '@/stores/chat';
import { avatarChar, fmtListTime } from '@/utils/chatModel';

const router = useRouter();
const chat = useChatStore();
const contacts = ref([]);
const report = ref({ unread: 0, reporters: 0, last_text: '', last_sender: '', last_at: '' });
const loaded = ref(false);
const failed = ref(false);
const kw = ref('');

async function load() {
  try {
    const j = await fetchContacts();
    contacts.value = j.contacts || [];
    report.value = j.report || report.value;
    failed.value = false;
    chat.refresh();
  } catch (_) {
    failed.value = !loaded.value;
  } finally {
    loaded.value = true;
  }
}
useActivatedLoad(load);
usePoll(load, 15000);

const list = computed(() => {
  const k = kw.value.trim();
  return k ? contacts.value.filter((c) => c.name.includes(k) || (c.dept || '').includes(k)) : contacts.value;
});
const reportSub = computed(() => {
  const r = report.value;
  if (!r.last_at) return '今天还没有人汇报，来发第一条';
  return `${r.last_sender}：${r.last_text}`;
});
const badge = (n) => (n > 99 ? '99+' : String(n));
</script>

<template>
  <div class="m-page ch" data-m-page="chat" data-chat-home>
    <MHead title="沟通" />
    <div class="m-scroll">
      <button type="button" class="ch-row ch-report" data-chat-report-entry @click="router.push('/chat/report')">
        <span class="ch-ico"><el-icon><Document /></el-icon></span>
        <span class="ch-main">
          <span class="ch-top">
            <b>今日汇报</b>
            <i v-if="report.last_at">{{ fmtListTime(report.last_at) }}</i>
          </span>
          <span class="ch-sub">
            <span class="ch-txt">{{ reportSub }}</span>
            <span v-if="report.reporters" class="ch-cnt">{{ report.reporters }} 人已汇报</span>
          </span>
        </span>
        <span v-if="report.unread" class="ch-dot" data-chat-unread>{{ badge(report.unread) }}</span>
      </button>

      <div class="m-band">同事</div>
      <div class="m-search-row">
        <label class="m-search">
          <el-icon><Search /></el-icon>
          <input v-model="kw" type="search" placeholder="搜索姓名 / 部门" data-chat-search />
        </label>
      </div>
      <div v-if="!loaded" class="m-empty">加载中…</div>
      <div v-else-if="failed" class="m-empty">同事列表加载失败，<a href="#" @click.prevent="load">点此重试</a></div>
      <div v-else-if="!list.length" class="m-empty">{{ kw ? '没有匹配的同事' : '暂无同事' }}</div>
      <button
        v-for="c in list"
        :key="c.name"
        type="button"
        class="ch-row"
        :data-chat-contact="c.name"
        @click="router.push(`/chat/dm/${encodeURIComponent(c.name)}`)"
      >
        <span class="ch-ava">{{ avatarChar(c.name) }}</span>
        <span class="ch-main">
          <span class="ch-top">
            <b>{{ c.name }}</b>
            <i v-if="c.last_at">{{ fmtListTime(c.last_at) }}</i>
          </span>
          <span class="ch-sub">
            <span class="ch-txt">{{ c.last_text ? (c.last_mine ? '我：' : '') + c.last_text : c.dept }}</span>
          </span>
        </span>
        <span v-if="c.unread" class="ch-dot" data-chat-unread>{{ badge(c.unread) }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.ch { background: #f5f5f5; }
.ch :deep(.m-head) { background: #fff; }
.ch :deep(.m-search-row) { background: #f5f5f5; }
.ch-row { display: flex; align-items: center; gap: var(--zz-space-12); width: 100%; min-height: 64px; padding: var(--zz-space-8) var(--zz-space-16); font: inherit; text-align: left; background: #fff; border: 0; border-bottom: 1px solid #f0f0f0; cursor: pointer; touch-action: manipulation; }
.ch-row:active { background: var(--zz-tap-active-bg); }
.ch-report { margin-bottom: var(--zz-space-8); border-bottom: 0; }
.ch-ico, .ch-ava { flex-shrink: 0; width: 44px; height: 44px; display: inline-flex; align-items: center; justify-content: center; border-radius: 4px; color: #fff; }
.ch-ico { font-size: 24px; background: var(--zz-m-accent); }
.ch-ava { font-size: var(--zz-fs-14); font-weight: 600; background: var(--zz-m-hero); }
.ch-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: var(--zz-space-4); }
.ch-top { display: flex; align-items: baseline; justify-content: space-between; gap: var(--zz-space-8); }
.ch-top b { font-size: var(--zz-fs-14); font-weight: 600; color: var(--zz-text); }
.ch-top i { flex-shrink: 0; font-size: var(--zz-fs-12); font-style: normal; color: #b0b0b0; }
.ch-sub { display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-8); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.ch-txt { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ch-cnt { flex-shrink: 0; color: var(--zz-m-accent); }
.ch-dot { flex-shrink: 0; min-width: 20px; padding: 0 var(--zz-space-4); font-size: var(--zz-fs-12); line-height: 20px; text-align: center; color: #fff; background: var(--zz-danger); border-radius: 10px; }
@media (min-width: 1024px) { .ch { max-width: 720px; margin: 0 auto; width: 100%; } }
</style>
