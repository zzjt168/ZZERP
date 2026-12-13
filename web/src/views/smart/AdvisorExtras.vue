<script setup>
// 经营参谋：投喂经营 / 微信汇报（只写泽众本地投喂箱）。旧版的「参谋 Agent」入口后端没有 /api/advisor/agent 接口，本页不迁。
import { ref } from 'vue';
import { feedAdvisor } from '@/api/smart';
import { notifyError, notifySuccess } from '@/utils/notify';

const emit = defineEmits(['fed']);
const title = ref('');
const text = ref('');
const feeding = ref(false);
const msg = ref('');
const err = ref('');

async function onFeed() {
  msg.value = '';
  err.value = '';
  if (!text.value.trim()) {
    err.value = '请先粘贴内容';
    return;
  }
  feeding.value = true;
  try {
    const r = await feedAdvisor(text.value.trim(), title.value.trim());
    msg.value = r.parsed ? `已收下，并识别出 ${r.parsed} 人的汇报条目` : '已收下，等 Cursor 更新经营参谋';
    text.value = '';
    notifySuccess('已提交投喂');
    emit('fed');
  } catch (e) {
    err.value = e.message || '提交失败';
    notifyError(e);
  } finally {
    feeding.value = false;
  }
}
</script>

<template>
  <div class="ax">
    <div class="ax-card" data-advisor-feed>
      <h4 class="ax-h">投喂经营 / 微信汇报</h4>
      <p class="ax-hint">把群里的工作汇报或一段经营说明粘贴过来；Cursor 会拿来更新判断。</p>
      <el-input v-model="title" placeholder="标题（可选，如：销售群汇报）" class="ax-gap" />
      <el-input v-model="text" type="textarea" :rows="5" placeholder="粘贴微信文字或经营说明…" />
      <el-button type="primary" :loading="feeding" class="ax-btn" data-advisor-feed-submit @click="onFeed">提交投喂</el-button>
      <p v-if="msg" class="ax-ok" data-advisor-msg>{{ msg }}</p>
      <p v-if="err" class="ax-err" data-advisor-err>{{ err }}</p>
    </div>
  </div>
</template>

<style scoped>
.ax { display: contents; }
.ax-card { padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; min-width: 0; }
.ax-h { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.ax-hint { margin: 0 0 var(--zz-space-8); color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.ax-btn { margin-top: var(--zz-space-8); }
.ax-gap { margin-bottom: var(--zz-space-8); }
.ax-ok { margin: var(--zz-space-8) 0 0; color: var(--zz-success-text); font-size: var(--zz-fs-12); }
.ax-err { margin: var(--zz-space-8) 0 0; color: var(--zz-danger); font-size: var(--zz-fs-12); }
</style>
