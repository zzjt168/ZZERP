<script>
export default { name: 'SaleOrderEdit' };
</script>

<script setup>
import { computed, nextTick, onActivated, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { ArrowDown, ArrowUp, Delete, Plus } from '@element-plus/icons-vue';
import StatusTag from '@/components/StatusTag.vue';
import ConvertDialog from './ConvertDialog.vue';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import {
  confirmOrder,
  deleteOrder,
  fetchLastPrice,
  fetchOrder,
  fetchSalespeople,
  fetchWarehouses,
  recallOrder,
  redStornoOrder,
  saveOrder,
  searchPartners,
  searchProducts,
} from '@/api/saleOrders';
import {
  DOC_KINDS,
  PHASE_TONE,
  applyProductToLine,
  blankLine,
  blankOrder,
  bookMapOf,
  docKind,
  editability,
  matchScanCode,
  pickLastPrice,
  snapshot,
  allocateAsmCost,
  stocktakeDiff,
  stocktakeImportLines,
  validateOrder,
  withCurrent,
  PRICE_STEP,
  QTY_STEP,
  QUICK_QTYS,
  stepValue,
} from '@/api/adapters/saleOrder';
import { fetchStock } from '@/api/stock';
import { clearDraft, draftKey, loadDraft, saveDraft } from '@/utils/orderDraft';
import { useAuthStore } from '@/stores/auth';
import { useTabsStore } from '@/stores/tabs';
import { calcLineAmount, calcTotals, fmtDate, fmtMoney } from '@/utils';

// 销售订单 / 进货订单共用本页：kind 决定单据类型、往来方（客户 / 供应商）、默认取价与路由
const props = defineProps({ kind: { type: String, default: 'so' } });
const K = docKind(props.kind);

const route = useRoute();
const router = useRouter();
const tabs = useTabsStore();
const auth = useAuthStore();

// keep-alive 下 useRoute() 会跟着当前激活的标签变，所以进来时就把自己的路径/单号定下来
const tabPath = route.path;
const orderId = Number(route.params.id || 0);
const LIST_PATH = K.listPath;
const COLS = K.noPrice ? ['product', 'qty', 'note'] : ['product', 'qty', 'price', 'note'];

const wide = useIsWide();
const root = ref(null);
const form = reactive(blankOrder({ user: auth.user, today: fmtDate(new Date()) }));
const baseline = ref('');
const loading = ref(false);
const loadError = ref('');
const busy = ref(false);
const errors = reactive({ partner: '', warehouseTo: '', lines: {}, general: '' });

const canWrite = computed(() => auth.can(K.writePerm));
const canConvert = computed(() => !!K.convertTo && auth.can(DOC_KINDS[K.convertTo].writePerm));
const convertRef = ref(null);
const ed = computed(() => editability(form, canWrite.value, props.kind));
const readonly = computed(() => !ed.value.editable);
const dirty = computed(() => !!baseline.value && snapshot(form) !== baseline.value);
const totals = computed(() => calcTotals(form.lines, K.stocktake ? 'count' : !!K.signedQty));
const isNew = !orderId;

// 盘点单：还没选商品的空行实盘数量留空（null = 还没盘；填 0 = 盘到没有了）
const prep = (l) => {
  Object.assign(l, { _opts: [], _loading: false, _q: '', _lq: null, _open: false, _exp: false, _t: 0, _seq: 0, _rev: 0 });
  if (K.stocktake && !l.sku && !l.qty) l.qty = null;
  return l;
};
const newLine = () => prep(blankLine());
const lineAmount = (row) => calcLineAmount(row);

/* ───────── 窄屏：数量 / 单价 +/- 步进与数量快捷值 ───────── */

const stepQty = (row, dir) => (row.qty = stepValue(row.qty, dir * QTY_STEP, K.signedQty ? -Infinity : 0));
const stepPrice = (row, dir) => (row.price = stepValue(row.price, dir * PRICE_STEP));
const setQty = (row, v) => (row.qty = v);

/* ───────── 新单本机草稿：中途掉登录 / 刷新 / 切走都不丢 ───────── */

const DKEY = draftKey(auth.user, props.kind);
const restoredAt = ref(0);
let draftTimer = 0;
function persistDraft() {
  clearTimeout(draftTimer);
  draftTimer = 0;
  if (isNew && !readonly.value && baseline.value) saveDraft(DKEY, form);
}
function restoreDraft() {
  const d = loadDraft(DKEY);
  if (!d) return;
  const { lines, ...head } = d.form;
  Object.assign(form, head);
  form.lines = (lines.length ? lines : [{}]).map((l) => prep({ ...blankLine(), ...l }));
  restoredAt.value = d.savedAt;
}
function discardDraft() {
  clearDraft(DKEY);
  restoredAt.value = 0;
  Object.assign(form, blankOrder({ user: auth.user, today: fmtDate(new Date()) }));
  form.lines.forEach(prep);
  if (!wide.value && form.lines.length) form.lines[0]._exp = true;
  baseline.value = snapshot(form);
}
const restoredText = computed(() => {
  const d = new Date(restoredAt.value);
  const p = (n) => String(n).padStart(2, '0');
  return `已恢复 ${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())} 自动保存的草稿`;
});

/* ───────── 下拉：客户 / 仓库 / 经手人 ───────── */

const partnerOpts = ref([]);
const partnerLoading = ref(false);
const whOpts = ref([]);
const spOpts = ref([]);
const partnerChoices = computed(() => withCurrent(partnerOpts.value, form.partner));
const whChoices = computed(() => withCurrent(whOpts.value, form.warehouse));
const spChoices = computed(() => withCurrent(withCurrent(spOpts.value, auth.user), form.salesperson));

let partnerTimer = 0;
function onPartnerQuery(q) {
  clearTimeout(partnerTimer);
  partnerTimer = setTimeout(async () => {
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

async function loadDropdowns() {
  const [p, w, s] = await Promise.allSettled([K.noPartner ? Promise.resolve([]) : searchPartners('', K.partnerKind), fetchWarehouses(), fetchSalespeople()]);
  if (p.status === 'fulfilled') partnerOpts.value = p.value;
  else notifyError(p.reason);
  if (w.status === 'fulfilled') whOpts.value = w.value;
  if (s.status === 'fulfilled') spOpts.value = s.value;
}

/* ───────── 盘点单：账面数（过账前取当前库存，过账后用单据上锁定的账面数）/ 差异 / 导入全仓 ───────── */

const stockRows = ref([]);
const bookMap = computed(() => bookMapOf(stockRows.value, form.warehouse));
const bookLoading = ref(false);
async function loadBook() {
  if (!K.stocktake) return;
  bookLoading.value = true;
  try {
    stockRows.value = await fetchStock();
  } catch (e) {
    notifyError(e);
  } finally {
    bookLoading.value = false;
  }
}
const bookOf = (row) => (form.phase === 'posted' && row.bookQty != null ? row.bookQty : (bookMap.value.get(row.sku) ?? 0));
const diffOf = (row) => (row.qty == null || row.qty === '' ? null : stocktakeDiff(row.qty, bookOf(row)));
const diffText = (n) => (n == null ? '' : n > 0 ? `+${n}` : String(n));
const diffClass = (n) => (n > 0 ? 'diff-up' : n < 0 ? 'diff-down' : '');
const fmtQty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });
async function onImportAll() {
  if (readonly.value || bookLoading.value) return;
  await loadBook();
  const lines = stocktakeImportLines(stockRows.value, form.warehouse);
  if (!lines.length) return ElMessage.warning(`「${form.warehouse || '默认仓'}」没有账面库存大于 0 的商品`);
  const filled = form.lines.some((l) => l.sku);
  if (filled && !(await confirmAction({ title: '导入全仓商品', message: `将用「${form.warehouse || '默认仓'}」的 ${lines.length} 个商品替换当前明细（实盘数量先填账面数，请只改有差异的）。`, confirmText: '导入并替换' }))) return;
  form.lines = lines.map((l) => prep({ ...blankLine(), ...l }));
  if (!wide.value && form.lines.length) form.lines[0]._exp = true;
  ElMessage.success(`已导入 ${lines.length} 个商品，请把实盘数量改成实际盘到的数`);
}
if (K.stocktake) watch(() => form.warehouse, () => form.phase !== 'posted' && loadBook());

/* ───────── 拆装单：按原料成本分摊成品单价 ───────── */
const isAsm = K.tag === '[拆装]';
function onAllocateAsm() {
  if (readonly.value) return;
  const r = allocateAsmCost(form.lines);
  if (!r) return ElMessage.warning('需要至少一行拆出（数量填负数）和一行装出（数量填正数），并先填好拆出行的单价（成本）');
  form.lines.forEach((l) => {
    if (l.sku && Number(l.qty) > 0) l.price = r.unitCost;
  });
  ElMessage.success(`已按原料总成本 ${r.totalCost} 把 ${r.madeCount} 个成品行的单价设为 ${r.unitCost}`);
}

/* ───────── 明细：商品搜索 / 扫码 ───────── */

const rowChoices = (row) => {
  if (row.sku && !row._opts.some((p) => p.sku === row.sku)) {
    return [{ id: row.productId, sku: row.sku, name: row.name, unit: row.unit, price: row.price, cost: row.price, stock: null }, ...row._opts];
  }
  return row._opts;
};

async function runProductSearch(row, q) {
  const my = ++row._seq;
  row._loading = true;
  try {
    const list = await searchProducts(q);
    if (my !== row._seq) return null;
    row._opts = list;
    row._lq = q;
    return list;
  } catch (e) {
    if (my === row._seq) notifyError(e);
    return null;
  } finally {
    if (my === row._seq) row._loading = false;
  }
}

function onProductQuery(row, q) {
  row._q = q.trim();
  clearTimeout(row._t);
  row._t = setTimeout(() => {
    row._t = 0;
    runProductSearch(row, row._q);
  }, 150);
}

function onProductVisible(row, open) {
  row._open = open;
  if (open && !row._opts.length) runProductSearch(row, '');
}

/**
 * 扫码枪：条码快速敲入后紧跟 Enter，此时防抖查询还没发出，下拉里还是旧结果。
 * 这里拦在 el-select 之前，按输入框里的实际文本立即查一次，条码/货号精确命中（或唯一结果）直接带入。
 */
async function onProductKeydown(e, row, ri) {
  if (e.key !== 'Enter' || e.isComposing) return;
  const text = String((e.target && e.target.value) || '').trim();
  if (!text) {
    if (!row._open && row.sku) {
      e.preventDefault();
      e.stopPropagation();
      focusCell(ri, 'qty');
    }
    return;
  }
  if (row._lq === text) return;
  e.preventDefault();
  e.stopPropagation();
  clearTimeout(row._t);
  row._t = 0;
  row._q = text;
  const list = await runProductSearch(row, text);
  const hit = matchScanCode(list || [], text);
  if (hit) pickProduct(row, ri, hit);
  else if (list && !list.length) ElMessage.warning(`未找到商品「${text}」`);
}

function onProductChange(row, ri, sku) {
  if (!sku) {
    Object.assign(row, { productId: null, sku: '', name: '', unit: '', price: 0, qty: K.stocktake ? null : 0 });
    return;
  }
  const hit = rowChoices(row).find((p) => p.sku === sku);
  if (hit) pickProduct(row, ri, hit);
}

function pickProduct(row, ri, p) {
  applyProductToLine(row, p, K.priceKey, { blankQty: !!K.stocktake });
  // 扫码路径绕过了 el-select 自己的选中流程：换 key 重建下拉，收起弹层并清掉输入框里残留的条码
  row._rev += 1;
  row._open = false;
  row._opts = [p, ...row._opts.filter((x) => x.sku !== p.sku)];
  row._lq = row._q;
  // 自动带单价：先放档案价（销售价 / 采购价），再异步换成该往来最近成交价（不覆盖手改价）
  const catalog = p[K.priceKey];
  if (form.partner) {
    fetchLastPrice(form.partner, p.sku, K.priceSide).then((last) => {
      const price = pickLastPrice(row.price, catalog, last);
      if (price != null && row.sku === p.sku) row.price = price;
    });
  }
  nextTick(() => focusCell(ri, 'qty'));
}

/* ───────── 明细：跳格 / 增删行 ───────── */

function focusCell(ri, col) {
  const el = root.value && root.value.querySelector(`[data-cell="${ri}|${col}"] input`);
  if (el) {
    el.focus();
    if (el.select && col !== 'product') el.select();
  }
}

/** 窄屏明细是可展开卡片，同一时刻只展开一行 */
function openLine(ri) {
  form.lines.forEach((l, i) => (l._exp = i === ri));
}
function toggleLine(row) {
  const open = !row._exp;
  form.lines.forEach((l) => (l._exp = false));
  row._exp = open;
}

function addLine(focus = true) {
  form.lines.push(newLine());
  if (!wide.value) openLine(form.lines.length - 1);
  if (focus) nextTick(() => focusCell(form.lines.length - 1, 'product'));
}

function removeLine(ri) {
  if (form.lines.length === 1) form.lines.splice(0, 1, newLine());
  else form.lines.splice(ri, 1);
}

const lineTitle = (row) => row.name || '未选择商品';
const lineSub = (row) =>
  row.sku && K.stocktake ? (row.qty == null || row.qty === '' ? `${row.sku} · 账面 ${fmtQty(bookOf(row))} → 实盘还没填` : `${row.sku} · 账面 ${fmtQty(bookOf(row))} → 实盘 ${fmtQty(row.qty)}（差异 ${diffText(diffOf(row))}）`) : row.sku ? (K.noPrice ? `${row.sku} · ${row.qty || 0}${row.unit || ''}` : `${row.sku} · ${row.qty || 0}${row.unit || ''} × ${fmtMoney(row.price)}`) : '点开选择商品 / 扫码';

function goNext(ri, col) {
  const ci = COLS.indexOf(col);
  if (ci < COLS.length - 1) return focusCell(ri, COLS[ci + 1]);
  const last = ri === form.lines.length - 1;
  if (!last) return focusCell(ri + 1, 'product');
  if (!form.lines[ri].sku) return focusCell(ri, 'product');
  addLine();
}

function onCellKeydown(e, ri, col) {
  if (e.isComposing || readonly.value) return;
  if (e.key === 'Enter') {
    e.preventDefault();
    goNext(ri, col);
  } else if (e.key === 'Tab' && !e.shiftKey && col === 'note' && ri === form.lines.length - 1 && form.lines[ri].sku) {
    e.preventDefault();
    goNext(ri, col);
  }
}

const rowClass = ({ rowIndex }) => (errors.lines[rowIndex] ? 'row-err' : '');

/* ───────── 加载 / 脏检查 / 关闭 ───────── */

async function load() {
  if (orderId) {
    loading.value = true;
    loadError.value = '';
    try {
      Object.assign(form, await fetchOrder(orderId, props.kind));
      tabs.setTitle(tabPath, `${K.title} ${form.docNo}`);
    } catch (e) {
      loadError.value = e.message;
    } finally {
      loading.value = false;
    }
  }
  form.lines.forEach(prep);
  if (!wide.value && isNew && form.lines.length) form.lines[0]._exp = true;
  baseline.value = snapshot(form);
  if (isNew) {
    restoreDraft();
    if (restoredAt.value && !wide.value && form.lines.length) form.lines[0]._exp = true;
  }
}

const confirmDiscard = async () =>
  !dirty.value ||
  confirmAction({ title: '放弃修改', message: '有未保存的修改，确定放弃并关闭？', confirmText: '放弃并关闭', cancelText: '继续编辑', danger: true });

function closeSelf(next = LIST_PATH) {
  if (isNew) {
    clearTimeout(draftTimer);
    clearDraft(DKEY);
  }
  tabs.close(tabPath, route.path);
  router.push(next);
}

async function onCancel() {
  if (busy.value) return;
  if (!(await confirmDiscard())) return;
  closeSelf();
}

/** 保存/审核成功后：新单换成「单据 id」标签（关掉 new 标签），老单就地刷新 */
function afterSaved(doc) {
  if (isNew) {
    baseline.value = snapshot({ ...form, id: doc.id });
    closeSelf(`${LIST_PATH}/${doc.id}`);
    return;
  }
  Object.assign(form, doc);
  form.lines.forEach(prep);
  baseline.value = snapshot(form);
  tabs.setTitle(tabPath, `${K.title} ${form.docNo}`);
}

/* ───────── 校验 / 保存 / 审核 / 弃审 / 删除 ───────── */

function check() {
  const v = validateOrder(form, K.partnerLabel, { noPartner: K.noPartner, toWarehouse: K.toWarehouse, signedQty: K.signedQty, stocktake: K.stocktake });
  errors.partner = v.errors.partner;
  errors.warehouseTo = v.errors.warehouseTo;
  errors.lines = v.errors.lines;
  errors.general = v.errors.general;
  if (v.ok) return true;
  ElMessage.error(v.messages[0]);
  const firstBad = Object.keys(v.errors.lines)[0];
  if (!wide.value && firstBad != null) openLine(Number(firstBad));
  if (v.errors.partner) nextTick(() => root.value && root.value.querySelector('[data-field="partner"] input')?.focus());
  else if (firstBad != null) nextTick(() => focusCell(Number(firstBad), form.lines[firstBad].sku ? 'qty' : 'product'));
  else nextTick(() => focusCell(0, 'product'));
  return false;
}

watch(
  () => snapshot(form),
  () => {
    errors.partner = '';
    errors.warehouseTo = '';
    errors.lines = {};
    errors.general = '';
  },
);

async function onSave() {
  if (busy.value || readonly.value || !check()) return;
  busy.value = true;
  try {
    const doc = await saveOrder(form, props.kind);
    notifySuccess(`已保存 ${doc.docNo}`);
    afterSaved(doc);
  } catch (e) {
    notifyError(e);
  } finally {
    busy.value = false;
  }
}

const askForce = (tip) => confirmAction({ title: '审核确认', message: tip, confirmText: '继续审核' });

async function onSaveAndConfirm() {
  if (busy.value || readonly.value || !check()) return;
  if (!(await confirmAction({ title: `审核${K.noun}`, message: `保存并审核该${K.title}？审核后不能直接修改，${K.recall ? '需先弃审' : '更正走「红冲」'}。`, confirmText: '保存并审核' }))) return;
  busy.value = true;
  let doc = null;
  try {
    doc = await saveOrder(form, props.kind);
  } catch (e) {
    notifyError(e);
    busy.value = false;
    return;
  }
  try {
    doc = await confirmOrder(doc.id, askForce);
    notifySuccess(`已审核 ${doc.docNo}`);
  } catch (e) {
    if (e.cancelled) ElMessage.warning(`已保存为草稿 ${doc.docNo}，未审核`);
    else ElMessage.error(`草稿 ${doc.docNo} 已保存，但审核失败：${e.message}`);
  }
  busy.value = false;
  afterSaved(doc);
}

async function onRecall() {
  if (!(await confirmAction({ title: '弃审订单', message: `确认弃审订单「${form.docNo}」？订单将回到草稿；已转出下游单据的订单不能弃审。`, confirmText: '弃审', danger: true }))) return;
  busy.value = true;
  try {
    afterSaved(await recallOrder(form.id));
    notifySuccess('已弃审，订单回到草稿');
  } catch (e) {
    notifyError(e);
  } finally {
    busy.value = false;
  }
}

async function onStorno() {
  if (!(await confirmAction({ title: `红冲${K.title}`, message: `确认红冲${K.title}「${form.docNo}」？将生成一张数量金额取反的红字单并同步冲回库存 / 往来，原单保留并标为「已红冲」；这不是退货，红冲后不能撤销。`, confirmText: '红冲', danger: true }))) return;
  busy.value = true;
  try {
    await redStornoOrder(form.id);
    notifySuccess('已红冲，已生成红字单');
    await load();
  } catch (e) {
    notifyError(e);
  } finally {
    busy.value = false;
  }
}

async function onDelete() {
  if (!(await confirmAction({ title: `删除${K.noun}`, message: `确定删除${K.noun}「${form.docNo}」？删除后不可恢复${form.phase === 'posted' && K.deletePosted ? '；已过账的会先反冲库存再删除' : ''}。`, danger: true }))) return;
  busy.value = true;
  try {
    await deleteOrder(form.id);
    notifySuccess('已删除');
    baseline.value = snapshot(form);
    closeSelf();
  } catch (e) {
    notifyError(e);
  } finally {
    busy.value = false;
  }
}

/** F5：只重新取本单数据（有未保存修改先确认）；新单没有可刷新的 */
async function onReload() {
  if (!orderId || busy.value) return;
  if (!(await confirmDiscard())) return;
  await load();
  notifySuccess('已刷新');
}

// F1 新增单据 / F2 保存 / F5 刷新本单 / Esc 取消；弹窗、下拉打开时 Esc 先留给它们
useHotkeys({
  F1: () => (isNew ? false : router.push(K.newPath)),
  F2: () => onSave(),
  F5: () => onReload(),
  // 让出本次按键：否则确认框刚挂载就会被同一个 Esc 关掉
  Escape: () => setTimeout(onCancel, 0),
});

const onHidden = () => document.visibilityState === 'hidden' && persistDraft();

watch(
  () => snapshot(form),
  () => {
    if (!isNew || !baseline.value) return;
    clearTimeout(draftTimer);
    draftTimer = setTimeout(persistDraft, 600);
  },
);

const onBeforeUnload = (e) => {
  if (dirty.value) e.preventDefault();
};

/**
 * 从客户列表「开单」进来：路径带 ?partner=客户名，新单且客户还空着就直接带入。
 * 标签 keep-alive 时这个新单标签可能早就开着，所以每次激活都看一眼；用完立刻清掉 query，免得刷新重复带入。
 */
function applyQueryPartner() {
  if (!isNew || route.path !== tabPath) return;
  const name = String(route.query.partner || '').trim();
  if (!name) return;
  router.replace({ path: tabPath });
  if (readonly.value || form.partner) return;
  const clean = !dirty.value;
  form.partner = name;
  if (clean && baseline.value) baseline.value = snapshot(form);
  nextTick(() => focusCell(0, 'product'));
}
onActivated(applyQueryPartner);

onMounted(async () => {
  tabs.setGuard(tabPath, async () => {
    const ok = await confirmDiscard();
    if (ok && isNew) {
      clearTimeout(draftTimer);
      clearDraft(DKEY);
    }
    return ok;
  });
  window.addEventListener('beforeunload', onBeforeUnload);
  window.addEventListener('pagehide', persistDraft);
  document.addEventListener('visibilitychange', onHidden);
  await Promise.all([load(), loadDropdowns(), loadBook()]);
  if (isNew && !form.partner) nextTick(() => root.value && root.value.querySelector('[data-field="partner"] input')?.focus());
});
onBeforeUnmount(() => {
  clearTimeout(draftTimer);
  window.removeEventListener('beforeunload', onBeforeUnload);
  window.removeEventListener('pagehide', persistDraft);
  document.removeEventListener('visibilitychange', onHidden);
  tabs.setGuard(tabPath, null);
});
</script>

<template>
  <div ref="root" v-loading="loading" class="soe">
    <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
    <el-alert v-else-if="readonly && ed.reason" :title="ed.reason" type="info" show-icon :closable="false" />
    <el-alert v-if="restoredAt" class="soe-restored" :title="restoredText" type="info" show-icon :closable="false">
      <el-button class="soe-restored-btn" size="small" @click="discardDraft">丢弃，重新开单</el-button>
    </el-alert>

    <section class="soe-head">
      <el-form label-position="left" label-width="82px" class="soe-form" @submit.prevent>
        <el-form-item label="单据编号">
          <span class="docno">{{ form.docNo || '保存后自动生成' }}</span>
          <StatusTag v-if="form.id" :label="form.statusLabel" :tone="PHASE_TONE[form.phase]" class="docst" />
        </el-form-item>
        <el-form-item label="业务日期">
          <el-date-picker
            v-model="form.docDate"
            type="date"
            value-format="YYYY-MM-DD"
            :clearable="false"
            :disabled="readonly"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="经手人">
          <el-select
            v-model="form.salesperson"
            filterable
            allow-create
            default-first-option
            :disabled="readonly || !isNew"
            placeholder="默认当前用户"
            style="width: 100%"
          >
            <el-option v-for="s in spChoices" :key="s.name" :label="s.name" :value="s.name" />
          </el-select>
        </el-form-item>
        <el-form-item :label="K.toWarehouse ? K.whLabel : '仓库'">
          <el-select
            v-model="form.warehouse"
            filterable
            :disabled="readonly"
            style="width: 100%"
          >
            <el-option v-for="w in whChoices" :key="w.name" :label="w.name" :value="w.name" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="K.toWarehouse" :label="K.toWhLabel" required :error="errors.warehouseTo">
          <el-select v-model="form.warehouseTo" filterable :disabled="readonly" placeholder="选择调入仓库" style="width: 100%">
            <el-option v-for="w in withCurrent(whOpts, form.warehouseTo)" :key="w.name" :label="w.name" :value="w.name" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="!K.noPartner" :label="K.partnerLabel" required :error="errors.partner" class="span2" data-field="partner">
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
            @change="() => nextTick(() => focusCell(0, 'product'))"
          >
            <el-option v-for="p in partnerChoices" :key="p.name" :label="p.name" :value="p.name">
              <span>{{ p.name }}</span>
              <span v-if="p.contact || p.phone" class="opt-sub">{{ p.contact }} {{ p.phone }}</span>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="备注" class="span2">
          <el-input v-model="form.remark" maxlength="200" :disabled="readonly" placeholder="单据备注" />
        </el-form-item>
      </el-form>
    </section>

    <section class="soe-lines">
      <div class="soe-linebar">
        <strong>商品明细</strong>
        <span class="hint">{{ isAsm ? '拆出的原料数量填负数、装出的成品数量填正数；过账后原料减库存、成品加库存' : '回车 / Tab 跳到下一格；备注格回车自动新增一行；扫码枪扫条码后回车直接带入商品' }}</span>
        <span class="spacer" />
        <el-button v-if="K.stocktake" :disabled="readonly" :loading="bookLoading" data-act="import-all" @click="onImportAll">导入全仓商品</el-button>
        <el-button v-if="isAsm" :disabled="readonly" data-act="allocate-asm" @click="onAllocateAsm">按原料成本分摊成品单价</el-button>
        <el-button :icon="Plus" :disabled="readonly" @click="addLine()">添加行</el-button>
      </div>
      <el-alert v-if="errors.general" :title="errors.general" type="error" show-icon :closable="false" />
      <div v-if="wide" class="soe-table zz-table">
        <el-table
          :data="form.lines"
          row-key="key"
          height="100%"
          :row-style="{ height: 'var(--row-h)' }"
          :header-row-style="{ height: 'var(--head-h)' }"
          :row-class-name="rowClass"
          empty-text="暂无明细"
        >
          <el-table-column label="序号" width="60" align="center">
            <template #default="{ $index }">{{ $index + 1 }}</template>
          </el-table-column>
          <el-table-column label="商品" min-width="340">
            <template #default="{ row, $index }">
              <div
                class="cell-wrap"
                :data-cell="`${$index}|product`"
                @keydown.capture="onProductKeydown($event, row, $index)"
              >
                <el-select
                  :model-value="row.sku"
                  filterable
                  :key="`${row.key}-${row._rev}`"
                  remote
                  default-first-option
                  clearable
                  :disabled="readonly"
                  :loading="row._loading"
                  :remote-method="(q) => onProductQuery(row, q)"
                  placeholder="输入名称 / 货号 / 条码，或扫码后回车"
                  popper-class="soe-product-pop"
                  style="width: 100%"
                  @change="(v) => onProductChange(row, $index, v)"
                  @visible-change="(v) => onProductVisible(row, v)"
                >
                  <el-option v-for="p in rowChoices(row)" :key="p.sku" :label="`${p.sku}  ${p.name}`" :value="p.sku">
                    <span class="opt-sku">{{ p.sku }}</span>
                    <span class="opt-name">{{ p.name }}</span>
                    <span v-if="p.stock != null" class="opt-sub">库存 {{ p.stock }}</span>
                    <span v-if="!K.noPrice" class="opt-price">{{ fmtMoney(p[K.priceKey]) }}</span>
                  </el-option>
                </el-select>
                <div v-if="errors.lines[$index]" class="row-msg">{{ errors.lines[$index] }}</div>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="unit" label="单位" width="80" show-overflow-tooltip />
          <el-table-column label="数量" width="130" align="right">
            <template #default="{ row, $index }">
              <div class="cell-wrap" :data-cell="`${$index}|qty`">
                <el-input-number
                  :model-value="K.stocktake ? row.qty : (row.qty || null)"
                  :controls="false"
                  :min="K.signedQty ? -999999 : 0"
                  :disabled="readonly"
                  placeholder="0"
                  inputmode="decimal"
                  style="width: 100%"
                  @update:model-value="(v) => (row.qty = v == null ? (K.stocktake ? null : 0) : v)"
                  @keydown="onCellKeydown($event, $index, 'qty')"
                />
              </div>
            </template>
          </el-table-column>
          <el-table-column v-if="K.stocktake" label="账面数" width="100" align="right">
            <template #default="{ row }"><span class="book">{{ row.sku ? fmtQty(bookOf(row)) : '' }}</span></template>
          </el-table-column>
          <el-table-column v-if="K.stocktake" label="差异" width="90" align="right">
            <template #default="{ row }"><span v-if="row.sku && diffOf(row) != null" class="diff" :class="diffClass(diffOf(row))">{{ diffText(diffOf(row)) }}</span></template>
          </el-table-column>
          <el-table-column v-if="!K.noPrice" label="单价" width="130" align="right">
            <template #default="{ row, $index }">
              <div class="cell-wrap" :data-cell="`${$index}|price`">
                <el-input-number
                  :model-value="row.price || null"
                  :controls="false"
                  :min="0"
                  :disabled="readonly"
                  placeholder="0.00"
                  inputmode="decimal"
                  style="width: 100%"
                  @update:model-value="(v) => (row.price = v == null ? 0 : v)"
                  @keydown="onCellKeydown($event, $index, 'price')"
                />
              </div>
            </template>
          </el-table-column>
          <el-table-column v-if="!K.noPrice" label="金额" width="140" align="right">
            <template #default="{ row }"><span class="amt">{{ fmtMoney(lineAmount(row)) }}</span></template>
          </el-table-column>
          <el-table-column label="备注" min-width="200">
            <template #default="{ row, $index }">
              <div class="cell-wrap" :data-cell="`${$index}|note`">
                <el-input
                  v-model="row.note"
                  maxlength="100"
                  :disabled="readonly"
                  placeholder="商品备注"
                  @keydown="onCellKeydown($event, $index, 'note')"
                />
              </div>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="72" align="center">
            <template #default="{ $index }">
              <el-button link type="danger" :icon="Delete" tabindex="-1" :disabled="readonly" title="删除此行" @click="removeLine($index)" />
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div v-else class="soe-cards">
        <div v-if="!form.lines.length" class="soe-empty">暂无明细</div>
        <div v-for="(row, ri) in form.lines" :key="row.key" class="lc" :class="{ 'is-open': row._exp, 'is-err': errors.lines[ri] }" :data-line="ri">
          <div class="lc-sum" role="button" tabindex="0" :aria-expanded="!!row._exp" @click="toggleLine(row)" @keydown.enter.prevent="toggleLine(row)">
            <span class="lc-no">{{ ri + 1 }}</span>
            <div class="lc-main">
              <div class="lc-name">{{ lineTitle(row) }}</div>
              <div class="lc-sub">{{ lineSub(row) }}</div>
              <div v-if="errors.lines[ri]" class="row-msg">{{ errors.lines[ri] }}</div>
            </div>
            <span v-if="!K.noPrice" class="lc-amt">{{ fmtMoney(lineAmount(row)) }}</span>
            <el-icon class="lc-arrow"><component :is="row._exp ? ArrowUp : ArrowDown" /></el-icon>
          </div>
          <div v-if="row._exp" class="lc-body">
            <div class="lc-f">
              <label>商品</label>
              <div class="cell-wrap" :data-cell="`${ri}|product`" @keydown.capture="onProductKeydown($event, row, ri)">
                <el-select
                  :key="`${row.key}-${row._rev}`"
                  :model-value="row.sku"
                  filterable
                  remote
                  default-first-option
                  clearable
                  :disabled="readonly"
                  :loading="row._loading"
                  :remote-method="(q) => onProductQuery(row, q)"
                  placeholder="名称 / 货号 / 条码，或扫码后回车"
                  popper-class="soe-product-pop"
                  style="width: 100%"
                  @change="(v) => onProductChange(row, ri, v)"
                  @visible-change="(v) => onProductVisible(row, v)"
                >
                  <el-option v-for="p in rowChoices(row)" :key="p.sku" :label="`${p.sku}  ${p.name}`" :value="p.sku">
                    <span class="opt-sku">{{ p.sku }}</span>
                    <span class="opt-name">{{ p.name }}</span>
                    <span v-if="p.stock != null" class="opt-sub">库存 {{ p.stock }}</span>
                    <span v-if="!K.noPrice" class="opt-price">{{ fmtMoney(p[K.priceKey]) }}</span>
                  </el-option>
                </el-select>
              </div>
            </div>
            <div class="lc-f">
              <label>数量{{ row.unit ? `（${row.unit}）` : '' }}</label>
              <div class="stp" :data-cell="`${ri}|qty`">
                <button type="button" class="stp-btn" aria-label="数量减一" :disabled="readonly || (!K.signedQty && !(row.qty > 0))" @click="stepQty(row, -1)">−</button>
                <el-input-number
                  :model-value="K.stocktake ? row.qty : (row.qty || null)"
                  :controls="false"
                  :min="K.signedQty ? -999999 : 0"
                  :disabled="readonly"
                  placeholder="0"
                  inputmode="decimal"
                  class="stp-input"
                  @update:model-value="(v) => (row.qty = v == null ? (K.stocktake ? null : 0) : v)"
                  @keydown="onCellKeydown($event, ri, 'qty')"
                />
                <button type="button" class="stp-btn" aria-label="数量加一" :disabled="readonly" @click="stepQty(row, 1)">+</button>
              </div>
              <div class="chips" role="group" aria-label="数量快捷值">
                <button v-for="q in QUICK_QTYS" :key="q" type="button" class="chip" :class="{ 'is-on': row.qty === q }" :disabled="readonly" @click="setQty(row, q)">{{ q }}</button>
                <button
                  type="button"
                  class="chip"
                  :class="{ 'is-on': row.boxQty > 0 && row.qty === row.boxQty }"
                  :disabled="readonly || !(row.boxQty > 0)"
                  :title="row.boxQty > 0 ? `整箱 ${row.boxQty}` : '该商品未设置整箱规格'"
                  @click="setQty(row, row.boxQty)"
                >整箱{{ row.boxQty > 0 ? ` ${row.boxQty}` : '' }}</button>
              </div>
            </div>
            <div v-if="!K.noPrice" class="lc-f">
              <label>单价</label>
              <div class="stp" :data-cell="`${ri}|price`">
                <button type="button" class="stp-btn" aria-label="单价减" :disabled="readonly || !(row.price > 0)" @click="stepPrice(row, -1)">−</button>
                <el-input-number
                  :model-value="row.price || null"
                  :controls="false"
                  :min="0"
                  :disabled="readonly"
                  placeholder="0.00"
                  inputmode="decimal"
                  class="stp-input"
                  @update:model-value="(v) => (row.price = v == null ? 0 : v)"
                  @keydown="onCellKeydown($event, ri, 'price')"
                />
                <button type="button" class="stp-btn" aria-label="单价加" :disabled="readonly" @click="stepPrice(row, 1)">+</button>
              </div>
            </div>
            <div class="lc-f">
              <label>备注</label>
              <div class="cell-wrap" :data-cell="`${ri}|note`">
                <el-input v-model="row.note" maxlength="100" :disabled="readonly" placeholder="商品备注" @keydown="onCellKeydown($event, ri, 'note')" />
              </div>
            </div>
            <el-button class="lc-del" type="danger" plain :icon="Delete" :disabled="readonly" @click="removeLine(ri)">删除此行</el-button>
          </div>
        </div>
      </div>
    </section>

    <footer class="soe-foot">
      <div class="sum">
        <span>有效明细 <b>{{ totals.count }}</b> 行</span>
        <span>合计数量 <b>{{ totals.totalQty.toLocaleString('zh-CN', { maximumFractionDigits: 4 }) }}</b></span>
        <span v-if="!K.noPrice">合计金额 <b class="money">{{ fmtMoney(totals.totalAmt) }}</b></span>
      </div>
      <span class="spacer" />
      <template v-if="readonly">
        <el-button v-if="form.id && K.convertTo && form.canConvert" type="primary" plain :disabled="!canConvert || busy" @click="convertRef.open(form.id)">{{ K.convertText }}</el-button>
        <el-button v-if="form.id && form.phase === 'posted' && form.canUnaudit" :disabled="!canWrite || busy" @click="onRecall">弃审</el-button>
        <el-button v-if="form.id && form.phase === 'posted' && !K.order && !K.deletePosted" type="danger" plain :disabled="!canWrite || busy" @click="onStorno">红冲</el-button>
        <el-button v-if="form.id && ((form.canForceDelete && K.order) || (K.deletePosted && form.phase === 'posted'))" type="danger" plain :disabled="!canWrite || busy" @click="onDelete">删除</el-button>
        <el-button class="foot-btn" title="快捷键 Esc" @click="onCancel">关闭</el-button>
      </template>
      <template v-else>
        <el-button v-if="form.id" type="danger" plain :disabled="busy" @click="onDelete">删除</el-button>
        <el-button class="foot-btn" :disabled="busy" title="快捷键 Esc" @click="onCancel">取消</el-button>
        <el-button class="foot-btn" :loading="busy" title="快捷键 F2" @click="onSave">保存</el-button>
        <el-button type="primary" :loading="busy" @click="onSaveAndConfirm">保存并审核</el-button>
      </template>
    </footer>

    <ConvertDialog v-if="K.convertTo" ref="convertRef" :kind="props.kind" @done="load" />
  </div>
</template>

<style scoped>
.soe { display: flex; flex-direction: column; height: 100%; min-height: 0; margin: calc(-1 * var(--zz-page-pad-x)); background: #fff; }
.soe-head { flex-shrink: 0; padding: var(--zz-space-12) var(--zz-page-pad-x) var(--zz-space-4); border-bottom: 1px solid var(--zz-border); }
.soe-form { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0 var(--zz-space-24); }
.soe-form :deep(.el-form-item) { margin-bottom: var(--zz-space-12); }
.soe-form .span2 { grid-column: span 2; }
.docno { font-weight: 600; font-variant-numeric: tabular-nums; }
.docst { margin-left: var(--zz-space-8); }

.soe-lines { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.soe-linebar { display: flex; align-items: center; gap: var(--zz-space-12); padding: var(--zz-space-8) var(--zz-page-pad-x); }
.soe-linebar .hint { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.spacer { flex: 1; }
.soe-table { flex: 1; min-height: 0; }
.soe-table :deep(.el-table__body td.el-table__cell) { font-variant-numeric: tabular-nums; }
.soe-table :deep(.row-err td.el-table__cell:first-child) { box-shadow: inset 3px 0 0 var(--zz-danger); }
.soe-table :deep(.row-err) { background: #fff2f0; }
.cell-wrap { width: 100%; }
.row-msg { color: var(--zz-danger); font-size: var(--zz-fs-12); line-height: 14px; }
.amt { font-weight: 600; }
.opt-sku { display: inline-block; min-width: 110px; color: var(--zz-text-secondary); }
.opt-name { margin-right: var(--zz-space-12); }
.opt-sub { margin-left: var(--zz-space-12); color: var(--zz-text-secondary); font-size: var(--zz-fs-12); }
.opt-price { float: right; color: var(--zz-text-secondary); }
:global(.soe-product-pop) { min-width: 520px !important; }

.soe-foot { flex-shrink: 0; display: flex; align-items: center; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-page-pad-x); border-top: 1px solid var(--zz-border); background: #fff; }
.soe-foot .sum { display: flex; gap: var(--zz-space-24); font-size: var(--zz-fs-14); color: var(--zz-text-secondary); }
.soe-foot .sum b { color: var(--zz-text); font-variant-numeric: tabular-nums; }
.soe-foot .sum .money { color: var(--zz-danger); font-size: var(--zz-fs-16); }

/* 窄屏：明细折叠成可展开卡片；整页滚动，合计 + 按钮固定在底部 */
.soe-cards { display: flex; flex-direction: column; gap: var(--zz-space-12); padding: var(--zz-space-12) var(--zz-page-pad-x); background: var(--zz-page-bg); }
.soe-empty { padding: var(--zz-space-24); text-align: center; color: var(--zz-text-secondary); }
.lc { background: #fff; border: 1px solid var(--zz-border); border-radius: 4px; }
.lc.is-err { border-color: var(--zz-danger); }
.lc.is-open { border-color: var(--zz-primary); }
.lc-sum { display: flex; align-items: center; gap: var(--zz-space-8); min-height: 64px; padding: var(--zz-space-8) var(--zz-space-12); cursor: pointer; touch-action: manipulation; user-select: none; transition: background var(--zz-tap-feedback-ms) ease; }
.lc-sum:active { background: var(--zz-tap-active-bg); }
.lc-no { flex-shrink: 0; width: 24px; height: 24px; line-height: 24px; text-align: center; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); background: var(--zz-muted-bg); border-radius: 2px; }
.lc-main { flex: 1; min-width: 0; }
.lc-name { font-size: var(--zz-fs-14); font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lc-sub { margin-top: var(--zz-space-4); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-variant-numeric: tabular-nums; }
.lc-amt { flex-shrink: 0; font-weight: 600; font-variant-numeric: tabular-nums; }
.lc-arrow { flex-shrink: 0; color: var(--zz-text-secondary); }
.lc-body { display: flex; flex-direction: column; gap: var(--zz-space-12); padding: var(--zz-space-12); border-top: 1px solid var(--zz-border); }
.lc-f { display: flex; flex-direction: column; gap: var(--zz-space-4); min-width: 0; }
.lc-f label { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.stp { display: flex; align-items: stretch; gap: var(--zz-op-gap); }
.stp-input { flex: 1; min-width: 0; width: auto; }
.stp-btn { flex-shrink: 0; width: var(--zz-op-min); height: var(--zz-op-min); padding: 0; font: inherit; font-size: 22px; line-height: 1; color: var(--zz-primary); background: var(--zz-info-bg); border: 1px solid var(--el-color-primary-light-5); border-radius: 2px; cursor: pointer; touch-action: manipulation; transition: background var(--zz-tap-feedback-ms) ease; }
.stp-btn:active:not(:disabled) { background: var(--zz-tap-active-bg); transform: scale(0.97); }
.stp-btn:disabled { color: var(--zz-text-secondary); background: var(--zz-muted-bg); border-color: var(--zz-border); cursor: not-allowed; }
.chips { display: flex; flex-wrap: wrap; gap: var(--zz-op-gap); }
.chip { min-width: var(--zz-op-min); height: var(--zz-op-min); padding: 0 var(--zz-space-12); font: inherit; font-size: var(--zz-fs-14); color: var(--zz-text); background: #fff; border: 1px solid var(--zz-border); border-radius: 2px; cursor: pointer; touch-action: manipulation; transition: background var(--zz-tap-feedback-ms) ease; }
.chip:active:not(:disabled) { background: var(--zz-tap-active-bg); }
.chip.is-on { color: #fff; background: var(--zz-primary); border-color: var(--zz-primary); }
.chip:disabled { color: var(--zz-text-secondary); background: var(--zz-muted-bg); cursor: not-allowed; }
.soe-restored { flex-shrink: 0; align-items: center; }
.soe-restored-btn { margin-left: var(--zz-space-12); }
.lc-del { align-self: flex-end; }

@media (max-width: 1023.98px) {
  .soe { overflow-y: auto; -webkit-overflow-scrolling: touch; }
  .soe-form { grid-template-columns: 1fr; }
  .soe-form .span2 { grid-column: auto; }
  .soe-lines { flex: 1 0 auto; }
  .soe-linebar { flex-wrap: wrap; }
  .soe-linebar .hint,
  .soe-linebar .spacer { display: none; }
  .soe-linebar .el-button { margin-left: auto; }
  .soe-foot { position: sticky; bottom: 0; z-index: 5; flex-wrap: wrap; gap: var(--zz-op-gap); padding-bottom: calc(var(--zz-space-8) + env(safe-area-inset-bottom)); box-shadow: 0 -1px 0 var(--zz-border); }
  .soe-foot .foot-btn,
  .soe-foot .el-button { height: var(--zz-op-min); }
  .soe-foot .sum { width: 100%; justify-content: space-between; gap: var(--zz-space-8); font-size: var(--zz-fs-13); }
  .soe-foot .spacer { display: none; }
  .soe-foot .el-button { flex: 1; min-width: 0; margin: 0; }
  :global(.soe-product-pop) { min-width: 0 !important; width: calc(100vw - var(--zz-space-16)) !important; }
}
.book { font-variant-numeric: tabular-nums; color: var(--zz-text-secondary); }
.diff { font-variant-numeric: tabular-nums; font-weight: 600; }
.diff-up { color: var(--zz-success-text, #2e7d32); }
.diff-down { color: var(--zz-warn-text); }
</style>
