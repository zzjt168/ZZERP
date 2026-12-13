<script setup>
// AI 助手录单：说一句话 → 分析意图（销售订单 / 销售单 / 进货订单）→ 核对 / 修改 → 生成草稿（只出草稿，不过账、不动库存）。
defineOptions({ name: 'SmartAiOrder' });
import { computed, onActivated, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import { createAiOrder, fetchAiExamples, parseAiOrder } from '@/api/smart';
import { AI_ORDER_TYPES, validateAiDraft } from '@/api/adapters/smartOps';
import { notifyError, notifySuccess } from '@/utils/notify';

const router = useRouter();
const text = ref('');
const useLlm = ref(true);
const examples = ref([]);
const draft = ref(null);
const lines = reactive([]);
const parsing = ref(false);
const creating = ref(false);
const err = ref('');
const created = ref(null);

const pct = computed(() => (draft.value && draft.value.confidence != null ? `${Math.round(draft.value.confidence * 100)}%` : '—'));

function applyDraft(d) {
  draft.value = d;
  lines.splice(0, lines.length, ...d.lines.map((l) => ({ ...l })));
}

async function onParse() {
  err.value = '';
  created.value = null;
  const t = text.value.trim();
  if (!t) {
    err.value = '请先说一句话';
    return null;
  }
  parsing.value = true;
  try {
    const d = await parseAiOrder(t, useLlm.value);
    applyDraft(d);
    return d;
  } catch (e) {
    err.value = e.message || '分析失败';
    return null;
  } finally {
    parsing.value = false;
  }
}

async function onCreate() {
  if (!draft.value || creating.value) return;
  const full = { ...draft.value, lines: lines.map((l) => ({ ...l })) };
  const msg = validateAiDraft(full);
  if (msg) {
    err.value = msg;
    return;
  }
  err.value = '';
  creating.value = true;
  try {
    const doc = await createAiOrder(full);
    created.value = doc;
    notifySuccess(`草稿已生成 ${doc.doc_no || ''}`);
  } catch (e) {
    err.value = e.message || '生成失败';
    notifyError(e);
  } finally {
    creating.value = false;
  }
}

async function onOneShot() {
  if (await onParse()) await onCreate();
}

const openDrafts = () => router.push('/drafts');

onActivated(async () => {
  if (!examples.value.length) examples.value = await fetchAiExamples();
});
</script>

<template>
  <div class="zz-page ai" data-ai-order>
    <h2 class="zz-page-title">AI助手录单</h2>
    <p class="zz-page-hint">说一句话 → 自动判断销售订单 / 销售单 / 进货订单 → 生成草稿（不过账，核对后再过账）</p>

    <div class="ai-card">
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="员工意图（一句话）">
          <el-input v-model="text" type="textarea" :rows="3" maxlength="300" placeholder="例如：给华为卖100个端子，单价2.5" data-ai-text />
        </el-form-item>
        <div class="ai-actions">
          <el-button type="primary" :loading="parsing" data-ai-parse @click="onParse">分析意图</el-button>
          <el-button :loading="parsing || creating" data-ai-oneshot @click="onOneShot">一键出草稿</el-button>
          <el-checkbox v-model="useLlm">本地大脑增强（未开机则自动用规则）</el-checkbox>
        </div>
      </el-form>
      <div v-if="examples.length" class="ai-ex">试试：<el-button v-for="e in examples" :key="e" size="small" text type="primary" data-ai-example @click="text = e">{{ e }}</el-button></div>
      <p v-if="err" class="ai-err" data-ai-err>{{ err }}</p>
    </div>

    <div v-if="draft" class="ai-card" data-ai-preview>
      <h4 class="ai-h">草稿预览</h4>
      <div class="ai-kpis">
        <label class="ai-f">单据类型
          <el-select v-model="draft.docType" data-ai-type>
            <el-option v-for="t in AI_ORDER_TYPES" :key="t.value" :label="t.label" :value="t.value" />
          </el-select>
        </label>
        <label class="ai-f">往来单位<el-input v-model="draft.partner" data-ai-partner /></label>
        <div class="ai-f">把握<b>{{ pct }}</b></div>
        <div class="ai-f">引擎<b>{{ draft.engine || '—' }}</b></div>
      </div>
      <p v-if="draft.intentReason" class="ai-sub">{{ draft.intentReason }}</p>
      <ul v-if="draft.warnings.length" class="ai-warns"><li v-for="w in draft.warnings" :key="w">{{ w }}</li></ul>
      <el-table :data="lines" class="ai-table" empty-text="尚未解析">
        <el-table-column label="品名" min-width="150"><template #default="{ row }"><el-input v-model="row.product_name" /></template></el-table-column>
        <el-table-column label="货号" min-width="120"><template #default="{ row }"><el-input v-model="row.sku" /></template></el-table-column>
        <el-table-column label="数量" width="120"><template #default="{ row }"><el-input-number v-model="row.qty" :min="0" :controls="false" inputmode="decimal" /></template></el-table-column>
        <el-table-column label="单价" width="120"><template #default="{ row }"><el-input-number v-model="row.price" :min="0" :controls="false" inputmode="decimal" /></template></el-table-column>
      </el-table>
      <p class="ai-sub">可改类型、往来、品名、数量、单价后再点「确认生成草稿」。只出草稿，不会直接过账。</p>
      <el-button type="primary" :loading="creating" data-ai-create @click="onCreate">确认生成草稿</el-button>
    </div>

    <div v-if="created" class="ai-card ai-ok" data-ai-created>
      草稿已生成：{{ created.doc_no || created.id }}（{{ created.type_label || '' }}）· 未过账
      <el-button text type="primary" @click="openDrafts">去业务草稿</el-button>
    </div>
  </div>
</template>

<style scoped>
.ai { max-width: 900px; }
.ai-card { margin-bottom: var(--zz-space-12); padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; }
.ai-h { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.ai-actions { display: flex; flex-wrap: wrap; align-items: center; gap: var(--zz-space-8); }
.ai-ex { margin-top: var(--zz-space-8); color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.ai-err { margin: var(--zz-space-8) 0 0; color: var(--zz-danger); font-size: var(--zz-fs-12); }
.ai-kpis { display: grid; grid-template-columns: 1fr; gap: var(--zz-space-8); }
.ai-f { display: flex; flex-direction: column; gap: var(--zz-space-4); color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.ai-f b { color: var(--zz-text); font-size: var(--zz-fs-14); line-height: 32px; }
.ai-sub { margin: var(--zz-space-8) 0; color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.ai-warns { margin: var(--zz-space-8) 0; padding-left: 18px; color: var(--zz-warn-text); font-size: var(--zz-fs-12); }
.ai-table { margin-top: var(--zz-space-8); }
.ai-ok { color: var(--zz-success-text); font-size: var(--zz-fs-14); }
@media (min-width: 1024px) { .ai-kpis { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
</style>
