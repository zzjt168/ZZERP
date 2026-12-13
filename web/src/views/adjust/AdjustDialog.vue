<script setup>
// 调价单 / 成本调整单的新建、编辑草稿、查看、确认、撤销、删除。草稿 + 确认两步：保存草稿不动任何数据，点「确认」才生效。
import { computed, reactive, ref } from 'vue';
import { Delete, Plus } from '@element-plus/icons-vue';
import StatusTag from '@/components/StatusTag.vue';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtDate, fmtMoney } from '@/utils';
import { confirmAdjust, deleteAdjust, fetchAdjust, revertAdjust, saveAdjust, searchAdjustProducts } from '@/api/adjust';
import { fetchStock } from '@/api/stock';
import { adjustKind, adjustToForm, blankAdjust, blankAdjustLine, estimateDelta, stockPickOptions, validateAdjust } from '@/api/adapters/adjust';
import { useAuthStore } from '@/stores/auth';

const props = defineProps({ kind: { type: String, required: true } });
const emit = defineEmits(['changed']);
const K = adjustKind(props.kind);
const wide = useIsWide();
const auth = useAuthStore();
const canWrite = computed(() => K.writePerms.some((p) => auth.can(p)));

const visible = ref(false);
const saving = ref(false);
const loading = ref(false);
const form = reactive(blankAdjust(''));
const errors = reactive({ general: '', lines: {} });
const stockOpts = ref([]);
const productOpts = ref([]);
const productLoading = ref(false);
let seq = 0;

const editable = computed(() => canWrite.value && form.status === 'draft');
const title = computed(() => (form.id ? `${K.title} ${form.docNo}` : `新增${K.title}`));
const isCost = props.kind === 'cost';

async function loadOptions() {
  if (isCost) {
    try {
      stockOpts.value = stockPickOptions(await fetchStock());
    } catch (e) {
      notifyError(e);
    }
  } else if (!productOpts.value.length) {
    await onProductQuery('');
  }
}

let timer = 0;
async function onProductQuery(q) {
  clearTimeout(timer);
  const run = async () => {
    const my = ++seq;
    productLoading.value = true;
    try {
      const list = await searchAdjustProducts(q.trim());
      if (my === seq) productOpts.value = list;
    } catch (e) {
      notifyError(e);
    } finally {
      if (my === seq) productLoading.value = false;
    }
  };
  if (!q) return run();
  timer = setTimeout(run, 200);
}

const productChoices = (line) => (line.sku && !productOpts.value.some((p) => p.sku === line.sku) ? [{ sku: line.sku, name: line.name }, ...productOpts.value] : productOpts.value);

function onProductPick(line, sku) {
  const p = productOpts.value.find((x) => x.sku === sku);
  if (!p) return;
  Object.assign(line, { sku: p.sku, name: p.name, unit: p.unit, curPrice: p.price, curTrade: p.trade, curCost: p.cost });
}

function onStockPick(line, value) {
  const o = stockOpts.value.find((x) => x.value === value);
  if (!o) return;
  Object.assign(line, { sku: o.sku, name: o.name, unit: o.unit, warehouse: o.warehouse, qty: o.qty, curCost: o.cost });
}

const stockValue = (l) => (l.sku && l.warehouse ? `${l.sku}|${l.warehouse}` : '');
const stockChoices = (l) => {
  const v = stockValue(l);
  return v && !stockOpts.value.some((o) => o.value === v) ? [{ value: v, label: `${l.sku}  ${l.name} @ ${l.warehouse}` }, ...stockOpts.value] : stockOpts.value;
};

const addLine = () => form.lines.push(blankAdjustLine(props.kind));
const removeLine = (i) => form.lines.splice(i, 1);

const num = (v) => (v == null ? '-' : fmtMoney(v));
const deltaText = (l) => {
  const d = editable.value ? estimateDelta(l) : l.deltaAmt;
  return d ? `${d > 0 ? '+' : ''}${fmtMoney(d)}` : '0.00';
};
const totalDelta = computed(() => form.lines.reduce((s, l) => s + (editable.value ? estimateDelta(l) : Number(l.deltaAmt || 0)), 0));

function reset(doc) {
  Object.assign(form, doc ? adjustToForm(doc, props.kind) : blankAdjust(fmtDate(new Date())));
  if (!doc) form.lines = [blankAdjustLine(props.kind)];
  errors.general = '';
  errors.lines = {};
}

async function open(row) {
  visible.value = true;
  reset(null);
  if (row) {
    loading.value = true;
    try {
      reset(await fetchAdjust(row.id));
    } catch (e) {
      notifyError(e);
      visible.value = false;
      return;
    } finally {
      loading.value = false;
    }
  }
  if (form.status === 'draft') loadOptions();
}

function check() {
  const v = validateAdjust(props.kind, form);
  errors.general = v.errors.general;
  errors.lines = v.errors.lines;
  return v.ok;
}

async function persist() {
  const doc = await saveAdjust(props.kind, form);
  reset(doc);
  return doc;
}

async function onSaveDraft() {
  if (saving.value || !editable.value || !check()) return;
  saving.value = true;
  try {
    await persist();
    notifySuccess('草稿已保存（确认前不会改动数据）');
    emit('changed');
  } catch (e) {
    notifyError(e, '保存失败');
  } finally {
    saving.value = false;
  }
}

const effectText = isCost
  ? '确认后将按「商品 × 仓库」改写库存加权成本（数量不变），之后的出库成本、库存金额、利润都会按新成本计算。'
  : '确认后将改写商品档案里已填写的零售价 / 批发价 / 进货价；不动库存、不动成本。';

async function onConfirm() {
  if (saving.value || !editable.value || !check()) return;
  if (!(await confirmAction({ title: `确认${K.title}`, message: effectText, confirmText: '确认生效' }))) return;
  saving.value = true;
  try {
    const saved = await persist();
    reset(await confirmAdjust(props.kind, saved.id));
    notifySuccess(`${K.title}已确认`);
    emit('changed');
  } catch (e) {
    notifyError(e, '确认失败');
    emit('changed');
  } finally {
    saving.value = false;
  }
}

async function onRevert() {
  if (saving.value || !canWrite.value) return;
  const confirmed = form.status === 'confirmed';
  const msg = confirmed ? '将把本单改过的价格 / 成本还原为改之前的值。如果之后又被别的单据改过，系统会拒绝并提示你另开一张单。' : '作废后这张草稿不再生效。';
  if (!(await confirmAction({ title: confirmed ? `撤销${K.title}` : '作废草稿', message: msg, confirmText: confirmed ? '撤销并还原' : '作废', danger: true }))) return;
  saving.value = true;
  try {
    reset(await revertAdjust(props.kind, form.id));
    notifySuccess(confirmed ? '已撤销并还原' : '已作废');
    emit('changed');
  } catch (e) {
    notifyError(e);
  } finally {
    saving.value = false;
  }
}

async function onDelete() {
  if (saving.value || !canWrite.value || !form.id) return;
  if (!(await confirmAction({ title: '删除单据', message: `确定删除 ${form.docNo}？`, confirmText: '删除', danger: true }))) return;
  saving.value = true;
  try {
    await deleteAdjust(props.kind, form.id);
    notifySuccess('已删除');
    visible.value = false;
    emit('changed');
  } catch (e) {
    notifyError(e);
  } finally {
    saving.value = false;
  }
}

useHotkeys({ F2: () => onSaveDraft() }, { modal: true, when: visible });
defineExpose({ open });
</script>

<template>
  <el-dialog v-model="visible" :title="title" :width="wide ? '820px' : undefined" :fullscreen="!wide" append-to-body destroy-on-close class="adj-dlg" :close-on-click-modal="false">
    <div v-loading="loading" :data-adjust-dialog="props.kind">
      <p class="adj-hint">{{ K.hint }}</p>
      <el-alert v-if="!canWrite" title="您的岗位没有开这张单的权限，只能查看" type="info" show-icon :closable="false" class="adj-alert" />
      <div v-if="form.id" class="adj-status">
        <StatusTag :label="form.status === 'draft' ? '草稿' : form.status === 'confirmed' ? '已确认' : '已作废'" :tone="form.status === 'draft' ? 'warn' : form.status === 'confirmed' ? 'success' : 'muted'" />
        <span v-if="form.status === 'draft'" class="adj-sub">草稿：还没有改动任何数据</span>
      </div>

      <el-form label-position="top" class="adj-head" @submit.prevent>
        <el-form-item label="业务日期" required>
          <el-date-picker v-model="form.docDate" type="date" value-format="YYYY-MM-DD" :clearable="false" :disabled="!editable" style="width: 100%" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" maxlength="200" :disabled="!editable" placeholder="例如：春季调价 / 盘盈成本补差" />
        </el-form-item>
      </el-form>

      <div v-if="errors.general" class="adj-err" data-adjust-error>{{ errors.general }}</div>

      <div v-for="(l, i) in form.lines" :key="l.key" class="adj-line" :data-adjust-line="i">
        <div class="adj-line-head">
          <el-select
            v-if="!isCost"
            :model-value="l.sku"
            filterable
            remote
            default-first-option
            :remote-method="onProductQuery"
            :loading="productLoading"
            :disabled="!editable"
            placeholder="输入名称 / 货号选择商品"
            class="adj-pick"
            data-adjust-product
            @change="(v) => onProductPick(l, v)"
            @visible-change="(v) => v && !productOpts.length && onProductQuery('')"
          >
            <el-option v-for="p in productChoices(l)" :key="p.sku" :label="`${p.sku}  ${p.name}`" :value="p.sku" />
          </el-select>
          <el-select
            v-else
            :model-value="stockValue(l)"
            filterable
            :disabled="!editable"
            placeholder="选择有库存的 商品 @ 仓库"
            class="adj-pick"
            data-adjust-stock
            @change="(v) => onStockPick(l, v)"
          >
            <el-option v-for="o in stockChoices(l)" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
          <el-button v-if="editable" :icon="Delete" text type="danger" aria-label="删除这一行" @click="removeLine(i)" />
        </div>

        <div v-if="l.sku" class="adj-cur">
          <template v-if="!isCost">
            {{ form.status === 'draft' ? '当前' : '改前' }}：零售价 {{ num(l.curPrice) }}　批发价 {{ num(l.curTrade) }}　进货价 {{ num(l.curCost) }}
          </template>
          <template v-else>
            {{ l.warehouse }}　库存 {{ l.qty }} {{ l.unit }}　{{ form.status === 'draft' ? '当前' : '改前' }}成本 {{ num(l.curCost) }}
          </template>
        </div>

        <div class="adj-inputs">
          <template v-if="!isCost">
            <label class="adj-f">新零售价<el-input-number v-model="l.newPrice" :min="0" :precision="4" :controls="false" :disabled="!editable" placeholder="不改" inputmode="decimal" data-adjust-new-price /></label>
            <label class="adj-f">新批发价<el-input-number v-model="l.newTrade" :min="0" :precision="4" :controls="false" :disabled="!editable" placeholder="不改" inputmode="decimal" data-adjust-new-trade /></label>
            <label class="adj-f">新进货价<el-input-number v-model="l.newCost" :min="0" :precision="4" :controls="false" :disabled="!editable" placeholder="不改" inputmode="decimal" data-adjust-new-cost /></label>
          </template>
          <template v-else>
            <label class="adj-f">新成本<el-input-number v-model="l.newCost" :min="0" :precision="4" :controls="false" :disabled="!editable" placeholder="必填" inputmode="decimal" data-adjust-new-cost /></label>
            <div class="adj-f">调整金额<b class="adj-delta">{{ deltaText(l) }}</b></div>
          </template>
        </div>
        <div v-if="errors.lines[i]" class="adj-err" data-adjust-line-error>{{ errors.lines[i] }}</div>
      </div>

      <div class="adj-foot-row">
        <el-button v-if="editable" :icon="Plus" data-adjust-add-line @click="addLine">添加一行</el-button>
        <span v-if="isCost && form.lines.length" class="adj-sub">调整金额合计 <b>{{ totalDelta > 0 ? '+' : '' }}{{ fmtMoney(totalDelta) }}</b></span>
      </div>
    </div>

    <template #footer>
      <el-button @click="visible = false">关闭</el-button>
      <el-button v-if="canWrite && form.id && form.status !== 'void'" type="danger" plain :loading="saving" data-adjust-revert @click="onRevert">{{ form.status === 'confirmed' ? '撤销' : '作废' }}</el-button>
      <el-button v-if="canWrite && form.id && form.status !== 'confirmed'" type="danger" plain :loading="saving" data-adjust-delete @click="onDelete">删除</el-button>
      <el-button v-if="editable" :loading="saving" data-adjust-save @click="onSaveDraft">保存草稿</el-button>
      <el-button v-if="editable" type="primary" :loading="saving" data-adjust-confirm @click="onConfirm">保存并确认</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.adj-hint { margin: 0 0 var(--zz-space-8); color: var(--zz-text-secondary); font-size: var(--zz-fs-12); line-height: 1.5; }
.adj-alert { margin-bottom: var(--zz-space-8); }
.adj-status { display: flex; align-items: center; gap: var(--zz-space-8); margin-bottom: var(--zz-space-8); }
.adj-sub { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.adj-head { display: grid; grid-template-columns: 1fr; gap: 0 var(--zz-space-12); }
.adj-err { margin: var(--zz-space-4) 0; color: var(--zz-danger); font-size: var(--zz-fs-12); }
.adj-line { margin-bottom: var(--zz-space-12); padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; }
.adj-line-head { display: flex; gap: var(--zz-space-8); align-items: center; }
.adj-pick { flex: 1; min-width: 0; }
.adj-cur { margin: var(--zz-space-8) 0 0; color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.adj-inputs { display: flex; flex-wrap: wrap; gap: var(--zz-space-12); margin-top: var(--zz-space-8); }
.adj-f { display: flex; flex-direction: column; gap: var(--zz-space-4); min-width: 120px; flex: 1; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.adj-f :deep(.el-input-number) { width: 100%; }
.adj-delta { font-size: var(--zz-fs-14); color: var(--zz-text); line-height: 32px; }
.adj-foot-row { display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-12); }
@media (min-width: 1024px) { .adj-head { grid-template-columns: 220px 1fr; } }
</style>
