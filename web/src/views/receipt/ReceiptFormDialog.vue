<script setup>
// 收款单 / 付款单新增 / 编辑弹窗（简化版：往来方 + 金额 + 备注，kind 决定）。草稿可改；已过账只读，更正走列表里的「红冲」。
import { computed, reactive, ref } from 'vue';
import { ElMessage } from 'element-plus';
import StatusTag from '@/components/StatusTag.vue';
import { useHotkeys } from '@/composables/useHotkeys';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtDate, fmtMoney } from '@/utils';
import { confirmOrder, searchPartners } from '@/api/saleOrders';
import { fetchReceipt, fetchReceivable, saveReceipt } from '@/api/receipts';
import { fetchArchives } from '@/api/archives';
import { PHASE_TONE, withCurrent } from '@/api/adapters/saleOrder';
import { blankReceipt, cashKind, receiptEditability, snapshotReceipt, validateReceipt } from '@/api/adapters/receipt';
import { useAuthStore } from '@/stores/auth';

const props = defineProps({ canWrite: Boolean, kind: { type: String, default: 'receipt' } });
const K = cashKind(props.kind);
const emit = defineEmits(['saved']);
const auth = useAuthStore();

const visible = ref(false);
const loading = ref(false);
const busy = ref(false);
const form = reactive(blankReceipt());
const errors = reactive({ partner: '', amount: '', accountFrom: '', accountTo: '' });
const accountOpts = ref([]);
const baseline = ref('');
const receivable = ref(null);

const ed = computed(() => receiptEditability(form, props.canWrite, props.kind));
const readonly = computed(() => !ed.value.editable);
const dirty = computed(() => !!baseline.value && snapshotReceipt(form) !== baseline.value);

const partnerOpts = ref([]);
const partnerLoading = ref(false);
const partnerChoices = computed(() => withCurrent(partnerOpts.value, form.partner));
let timer = 0;
function onPartnerQuery(q) {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    partnerLoading.value = true;
    try {
      partnerOpts.value = await searchPartners(q.trim(), K.partnerKind);
    } catch (e) {
      notifyError(e);
    } finally {
      partnerLoading.value = false;
    }
  }, 200);
}

async function onPartnerChange(name) {
  receivable.value = null;
  if (!name) return;
  const owe = await fetchReceivable(name, K.partnerKind);
  if (form.partner === name) receivable.value = owe;
}
const fillOwe = () => {
  if (receivable.value > 0) form.amount = receivable.value;
};

async function open(id) {
  Object.assign(form, blankReceipt({ user: auth.user, today: fmtDate(new Date()) }));
  Object.keys(errors).forEach((k) => (errors[k] = ''));
  receivable.value = null;
  visible.value = true;
  baseline.value = '';
  if (K.partnerMode === 'select') searchPartners('', K.partnerKind).then((l) => (partnerOpts.value = l)).catch(() => {});
  // 结算账户下拉取自「结算账户」档案；没有档案权限就退化成可手填
  if (K.accountLabel || K.transfer) {
    fetchArchives('settle')
      .then((r) => (accountOpts.value = r.rows.filter((a) => !a.disabled).map((a) => a.name)))
      .catch(() => (accountOpts.value = []));
  }
  if (id) {
    loading.value = true;
    try {
      Object.assign(form, await fetchReceipt(id, props.kind));
      if (form.phase === 'draft' && K.partnerMode === 'select') onPartnerChange(form.partner);
    } catch (e) {
      notifyError(e);
      visible.value = false;
      return;
    } finally {
      loading.value = false;
    }
  }
  baseline.value = snapshotReceipt(form);
}

function check() {
  const v = validateReceipt(form, props.kind);
  Object.assign(errors, v.errors);
  if (!v.ok) ElMessage.error(v.messages[0]);
  return v.ok;
}

async function onSave(andConfirm = false) {
  if (busy.value || readonly.value || !check()) return;
  if (andConfirm && !(await confirmAction({ title: `审核${K.title}`, message: `保存并审核${K.title}（${K.transfer ? `${form.accountFrom} → ${form.accountTo}` : form.partner || '无往来方'}，${fmtMoney(form.amount)}）？审核后${K.effect}，不能直接修改（更正走「${K.undo === 'void' ? '作废' : '红冲'}」）。`, confirmText: '保存并审核' }))) return;
  busy.value = true;
  let doc = null;
  try {
    doc = await saveReceipt(form, props.kind);
  } catch (e) {
    notifyError(e);
    busy.value = false;
    return;
  }
  if (andConfirm) {
    try {
      await confirmOrder(doc.id, (tip) => confirmAction({ title: '审核确认', message: tip, confirmText: '继续审核' }));
      notifySuccess(`已审核 ${doc.docNo}`);
    } catch (e) {
      if (e.cancelled) ElMessage.warning(`已保存为草稿 ${doc.docNo}，未审核`);
      else ElMessage.error(`草稿 ${doc.docNo} 已保存，但审核失败：${e.message}`);
    }
  } else {
    notifySuccess(`已保存 ${doc.docNo}`);
  }
  busy.value = false;
  baseline.value = snapshotReceipt({ ...form });
  visible.value = false;
  emit('saved');
}

async function beforeClose(done) {
  if (!dirty.value || (await confirmAction({ title: '放弃修改', message: '有未保存的修改，确定放弃并关闭？', confirmText: '放弃并关闭', cancelText: '继续编辑', danger: true }))) done();
}

useHotkeys({ F2: () => onSave(false) }, { modal: true, when: visible });

defineExpose({ open });
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="form.id ? `${K.title} ${form.docNo}` : `新增${K.title}`"
    width="520px"
    class="zz-dlg"
    destroy-on-close
    append-to-body
    :before-close="beforeClose"
  >
    <el-alert v-if="readonly && ed.reason" :title="ed.reason" type="info" show-icon :closable="false" class="rf-alert" />
    <el-form v-loading="loading" label-width="84px" @submit.prevent>
      <el-form-item label="状态">
        <StatusTag v-if="form.id" :label="form.statusLabel" :tone="PHASE_TONE[form.phase]" />
        <span v-else class="rf-sub">新单（保存后为草稿）</span>
      </el-form-item>
      <el-form-item v-if="K.partnerMode === 'text'" :label="K.partnerLabel" :error="errors.partner">
        <el-input v-model="form.partner" maxlength="60" :disabled="readonly" placeholder="选填，如供应商 / 单位名称" />
      </el-form-item>
      <el-form-item v-if="K.transfer" label="转出账户" required :error="errors.accountFrom">
        <el-select v-model="form.accountFrom" filterable allow-create default-first-option :disabled="readonly" placeholder="选择或输入转出账户" style="width: 100%">
          <el-option v-for="a in withCurrent(accountOpts.map((n) => ({ name: n })), form.accountFrom)" :key="a.name" :label="a.name" :value="a.name" />
        </el-select>
      </el-form-item>
      <el-form-item v-if="K.transfer" label="转入账户" required :error="errors.accountTo">
        <el-select v-model="form.accountTo" filterable allow-create default-first-option :disabled="readonly" placeholder="选择或输入转入账户" style="width: 100%">
          <el-option v-for="a in withCurrent(accountOpts.map((n) => ({ name: n })), form.accountTo)" :key="a.name" :label="a.name" :value="a.name" />
        </el-select>
      </el-form-item>
      <el-form-item v-if="K.partnerMode === 'select'" :label="K.partnerLabel" required :error="errors.partner">
        <el-select
          v-model="form.partner"
          filterable
          remote
          default-first-option
          :remote-method="onPartnerQuery"
          :loading="partnerLoading"
          :disabled="readonly"
          :placeholder="`输入${K.partnerLabel}名称搜索并选择`"
          style="width: 100%"
          @change="onPartnerChange"
        >
          <el-option v-for="p in partnerChoices" :key="p.name" :label="p.name" :value="p.name">
            <span>{{ p.name }}</span>
            <span v-if="p.contact || p.phone" class="rf-sub rf-opt">{{ p.contact }} {{ p.phone }}</span>
          </el-option>
        </el-select>
        <div v-if="receivable != null && !readonly" class="rf-owe">
          当前{{ K.owedLabel }} <b :class="{ 'is-owe': receivable > 0 }">{{ fmtMoney(receivable) }}</b>
          <el-link v-if="receivable > 0" type="primary" underline="never" class="rf-fill" @click="fillOwe">按{{ K.owedLabel }}填入金额</el-link>
        </div>
      </el-form-item>
      <el-form-item :label="K.amtLabel" required :error="errors.amount">
        <el-input-number v-model="form.amount" :min="K.signedAmount ? -999999999 : 0" :precision="2" :controls="false" :disabled="readonly" inputmode="decimal" style="width: 100%" />
      </el-form-item>
      <el-form-item v-if="K.accountLabel" :label="K.accountLabel">
        <el-select v-model="form.account" filterable allow-create default-first-option clearable :disabled="readonly" placeholder="选择或输入结算账户（选填）" style="width: 100%">
          <el-option v-for="a in withCurrent(accountOpts.map((n) => ({ name: n })), form.account)" :key="a.name" :label="a.name" :value="a.name" />
        </el-select>
      </el-form-item>
      <el-form-item label="业务日期">
        <el-date-picker v-if="form.id" v-model="form.docDate" type="date" value-format="YYYY-MM-DD" :clearable="false" :disabled="readonly" style="width: 100%" />
        <span v-else class="rf-sub">{{ form.docDate }}（保存时按当天记账）</span>
      </el-form-item>
      <el-form-item label="经手人"><span>{{ form.salesperson || auth.user }}</span></el-form-item>
      <el-form-item label="备注">
        <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="200" :disabled="readonly" :placeholder="K.noteHint" />
      </el-form-item>
    </el-form>
    <template #footer>
      <template v-if="readonly">
        <el-button @click="visible = false">关闭</el-button>
      </template>
      <template v-else>
        <el-button :disabled="busy" @click="beforeClose(() => (visible = false))">取消</el-button>
        <el-button :loading="busy" @click="onSave(false)">保存</el-button>
        <el-button type="primary" :loading="busy" @click="onSave(true)">保存并审核</el-button>
      </template>
    </template>
  </el-dialog>
</template>

<style scoped>
.rf-alert { margin-bottom: var(--zz-space-12); }
.rf-sub { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.rf-opt { margin-left: var(--zz-space-12); }
.rf-owe { width: 100%; margin-top: var(--zz-space-4); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.rf-owe .is-owe { color: var(--zz-danger); }
.rf-fill { margin-left: var(--zz-space-12); font-size: var(--zz-fs-12); }
</style>
