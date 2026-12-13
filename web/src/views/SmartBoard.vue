<script setup>
// AI 智管 / 信息类看板页（资金风控、人效薪酬、销售作战、经营参谋、司令台、组织人才、消息、单据同步穿透、AI 组织中枢）：
// 一份 sections 模型驱动，字段与链接都由 adapters/smart.js 给出。窄屏单列，桌面两列卡片。
import { computed, onActivated, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { Refresh, Search } from '@element-plus/icons-vue';
import { fetchBoard } from '@/api/smart';
import { filterSections, smartBoard } from '@/api/adapters/smart';
import { flatMenuItems } from '@/config/menu';
import { notifyError } from '@/utils/notify';
import AdvisorExtras from './smart/AdvisorExtras.vue';
import AbsorbPanel from './smart/AbsorbPanel.vue';

const props = defineProps({ board: { type: String, required: true } });
const B = smartBoard(props.board);
const router = useRouter();
const model = ref({ sub: '', sections: [], tabs: [], extras: '' });
const loading = ref(false);
const loadError = ref('');
const tab = ref(B.tabbed ? 'board' : '');
const q = ref('');
let seq = 0;

const activeTab = computed(() => tab.value || (model.value.tabs && model.value.tabs[0] ? model.value.tabs[0].id : ''));
const sections = computed(() => filterSections(model.value.sections, q.value, B.tabbed ? '' : activeTab.value));

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const m = await fetchBoard(props.board, tab.value);
    if (my !== seq) return;
    model.value = m;
    if (!B.tabbed && !tab.value && m.tabs && m.tabs[0]) tab.value = m.tabs[0].id;
  } catch (e) {
    if (my !== seq) return;
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}

watch(tab, () => B.tabbed && load());

const menuIndex = computed(() => new Map(flatMenuItems().map((i) => [i.id, i])));
function go(menuId) {
  const item = menuIndex.value.get(menuId);
  if (!item) return notifyError(new Error('该入口暂不可用'));
  router.push(item.path);
}

onActivated(load);
</script>

<template>
  <div class="zz-page sb" :data-smart-board="props.board">
    <div class="sb-hd">
      <div>
        <h2 class="zz-page-title">{{ B.title }}</h2>
        <p class="zz-page-hint" data-smart-sub>{{ model.sub }}</p>
      </div>
      <div class="sb-tools">
        <el-input v-if="model.search" v-model="q" :placeholder="model.search" clearable :prefix-icon="Search" class="sb-search" data-smart-search />
        <el-button :icon="Refresh" :loading="loading" data-smart-refresh @click="load">刷新</el-button>
      </div>
    </div>

    <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" class="sb-alert" />

    <div v-if="model.tabs && model.tabs.length" class="sb-tabs" role="tablist">
      <button v-for="t in model.tabs" :key="t.id" type="button" class="sb-tab" :class="{ 'is-on': activeTab === t.id }" role="tab" :data-smart-tab="t.id" @click="tab = t.id">{{ t.label }}</button>
    </div>

    <div v-loading="loading" class="sb-body">
      <template v-for="(s, i) in sections" :key="i">
        <div v-if="s.type === 'light'" class="sb-card sb-light" :class="s.tone ? `is-${s.tone}` : ''" data-smart-section="light">
          <strong>{{ s.title }}</strong>
          <div class="sb-sub sb-pre">{{ s.sub }}</div>
        </div>

        <div v-else-if="s.type === 'banner'" class="sb-card sb-banner sb-pre" data-smart-section="banner">{{ s.text }}</div>

        <div v-else-if="s.type === 'kpis'" class="sb-card" data-smart-section="kpis">
          <h4 v-if="s.title" class="sb-h">{{ s.title }}</h4>
          <div class="sb-kpis">
            <div v-for="k in s.items" :key="k.label" class="sb-kpi"><span class="l">{{ k.label }}</span><b class="v">{{ k.value }}</b></div>
          </div>
        </div>

        <div v-else-if="s.type === 'list'" class="sb-card" data-smart-section="list">
          <h4 v-if="s.title" class="sb-h">{{ s.title }}</h4>
          <div v-for="(it, j) in s.items" :key="j" class="sb-item">
            <div class="t">{{ it.title }}</div>
            <div v-if="it.sub" class="m sb-pre">{{ it.sub }}</div>
          </div>
          <div v-if="!s.items.length" class="sb-empty">{{ s.empty || '暂无' }}</div>
        </div>

        <div v-else-if="s.type === 'bullets'" class="sb-card" data-smart-section="bullets">
          <h4 v-if="s.title" class="sb-h">{{ s.title }}</h4>
          <ul v-if="s.items.length" class="sb-bullets">
            <li v-for="(it, j) in s.items" :key="j">
              <template v-if="typeof it === 'string'">{{ it }}</template>
              <template v-else>
                <div class="t"><span v-if="it.level" class="sb-lv">{{ it.level }}</span>{{ it.title }}</div>
                <div v-if="it.detail" class="m">{{ it.detail }}</div>
                <div v-if="it.owner" class="m">责任：{{ it.owner }}</div>
              </template>
            </li>
          </ul>
          <div v-else class="sb-empty">{{ s.empty || '暂无' }}</div>
        </div>

        <div v-else-if="s.type === 'notes'" class="sb-notes" data-smart-section="notes">
          <p v-for="(n, j) in s.items" :key="j">· {{ n }}</p>
        </div>

        <div v-else-if="s.type === 'pre'" class="sb-card" data-smart-section="pre">
          <h4 v-if="s.title" class="sb-h">{{ s.title }}</h4>
          <div v-if="s.meta" class="m">{{ s.meta }}</div>
          <pre class="sb-codeblock">{{ s.text }}</pre>
        </div>

        <div v-else-if="s.type === 'table'" class="sb-card sb-tablecard" data-smart-section="table">
          <h4 v-if="s.title" class="sb-h">{{ s.title }}</h4>
          <el-table :data="s.rows" stripe :empty-text="s.empty || '暂无'" class="sb-table">
            <el-table-column v-for="c in s.columns" :key="c.prop" :prop="c.prop" :label="c.label" :align="c.align || 'left'" min-width="110" show-overflow-tooltip>
              <template #default="{ row }">
                <el-link v-if="c.link && row.to" type="primary" underline="never" :data-smart-link="row.to" @click="go(row.to)">{{ row[c.prop] }}</el-link>
                <span v-else :class="{ 'is-warn': c.prop === 'empty' && row.warn }">{{ row[c.prop] }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div v-else-if="s.type === 'actions'" class="sb-actions" data-smart-section="actions">
          <el-button v-for="a in s.items" :key="a.to" :type="a.primary ? 'primary' : 'default'" :data-smart-go="a.to" @click="go(a.to)">{{ a.label }}</el-button>
        </div>

        <div v-else-if="s.type === 'cards'" class="sb-cards" data-smart-section="cards">
          <button v-for="c in s.items" :key="c.title" type="button" class="sb-msg" :class="`tone-${c.tone}`" :data-smart-go="c.to" @click="go(c.to)">
            <span class="n">{{ c.n }}</span>
            <span class="txt"><strong>{{ c.title }}</strong><small>{{ c.desc }}</small></span>
            <span class="go">打开 ›</span>
          </button>
        </div>
      </template>

      <AdvisorExtras v-if="model.extras === 'advisor'" @fed="load" />
      <AbsorbPanel v-if="model.extras === 'absorb'" @done="load" />
    </div>
  </div>
</template>

<style scoped>
.sb { max-width: 1120px; }
.sb-hd { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: var(--zz-space-12); }
.sb-tools { display: flex; gap: var(--zz-space-8); align-items: center; flex-wrap: wrap; }
.sb-search { width: 220px; }
.sb-alert { margin-bottom: var(--zz-space-12); }
.sb-tabs { display: flex; gap: var(--zz-space-8); overflow-x: auto; margin-bottom: var(--zz-space-12); padding-bottom: var(--zz-space-4); }
.sb-tab { flex: none; height: 32px; padding: 0 var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 16px; background: #fff; font-size: var(--zz-fs-14); cursor: pointer; }
.sb-tab.is-on { border-color: var(--el-color-primary); color: var(--el-color-primary); background: var(--el-color-primary-light-9); }
.sb-body { display: grid; grid-template-columns: 1fr; gap: var(--zz-space-12); min-height: 80px; }
.sb-card { padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; min-width: 0; }
.sb-h { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.sb-sub, .m { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); line-height: 1.6; }
.sb-pre { white-space: pre-line; }
.sb-light.is-red { border-color: #f0b4b4; background: #fff5f5; }
.sb-light.is-yellow { border-color: #f0d9a0; background: #fffaf0; }
.sb-light.is-green { border-color: #b7e0c0; background: #f4fbf6; }
.sb-banner { font-size: var(--zz-fs-14); line-height: 1.7; }
.sb-kpis { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--zz-space-8); }
.sb-kpi { display: flex; flex-direction: column; gap: var(--zz-space-4); padding: var(--zz-space-8) var(--zz-space-12); border-radius: 6px; background: var(--zz-muted-bg, #f5f7fa); }
.sb-kpi .l { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.sb-kpi .v { font-size: var(--zz-fs-14); font-variant-numeric: tabular-nums; }
.sb-item { padding: var(--zz-space-8) 0; border-top: 1px solid var(--zz-border); }
.sb-item:first-of-type { border-top: 0; }
.sb-item .t, .sb-bullets .t { font-size: var(--zz-fs-14); font-weight: 500; }
.sb-bullets { margin: 0; padding-left: 18px; font-size: var(--zz-fs-14); line-height: 1.7; }
.sb-lv { margin-right: var(--zz-space-8); padding: 0 6px; border-radius: 2px; background: var(--zz-warn-bg); color: var(--zz-warn-text); font-size: var(--zz-fs-12); }
.sb-empty { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.sb-notes { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.sb-notes p { margin: 0 0 var(--zz-space-4); }
.sb-codeblock { margin: var(--zz-space-8) 0 0; max-height: 60vh; overflow: auto; white-space: pre-wrap; word-break: break-all; font-size: var(--zz-fs-12); line-height: 1.6; }
.sb-tablecard { padding: var(--zz-space-8); }
.sb-actions { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); }
.sb-cards { display: grid; grid-template-columns: 1fr; gap: var(--zz-space-8); }
.sb-msg { display: flex; align-items: center; gap: var(--zz-space-12); width: 100%; padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; text-align: left; cursor: pointer; font-size: var(--zz-fs-14); }
.sb-msg .n { min-width: 36px; font-size: var(--zz-fs-16); font-weight: 600; text-align: center; font-variant-numeric: tabular-nums; }
.sb-msg .txt { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.sb-msg small { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.sb-msg .go { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.sb-msg.tone-rose .n { color: #d03050; }
.sb-msg.tone-amber .n { color: #d98200; }
.sb-msg.tone-blue .n { color: #2f6fed; }
.sb-msg.tone-green .n { color: #1f9d55; }
.is-warn { color: var(--zz-warn-text); }
@media (min-width: 1024px) {
  .sb-body { grid-template-columns: repeat(2, minmax(0, 1fr)); align-items: start; }
  .sb-body > .sb-banner, .sb-body > .sb-tablecard, .sb-body > .sb-actions, .sb-body > .sb-notes, .sb-body > .sb-cards { grid-column: 1 / -1; }
  .sb-kpis { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .sb-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
