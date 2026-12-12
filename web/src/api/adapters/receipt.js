// 收款单（简化版）：后端字段 <-> 前端字段的纯函数适配层（无依赖，可 node --test）。
// 后端：`/api/erp/docs`（type=receipt）。收款类单据没有商品明细，只有 往来单位 + 金额 + 备注；
// 过账（审核）才动现金流：草稿可改可删；已过账不能改 / 删 / 弃审（后端只有订单支持弃审），更正走「红冲」（生成一张负数对冲单）。
import { cleanRemark, orderPhase, orderStatusLabel } from './saleOrder.js';
import { asObj, toNum as num, toStr as str } from '../../utils/safe.js';

export const RECEIPT_TYPE = 'receipt';
export const RECEIPT_WRITE_PERM = 'erp.finance.write';

/**
 * 资金类单据（收款 / 付款 / 其他费用 / 其他收入 / 账户转款）共用一套列表 + 弹窗，差异收在这里：
 * partnerMode：select 从客户 / 供应商档案选（有应收 / 应付提示）；text 自由填对方名称（选填）；none 不要往来方（账户转款）。
 * accountLabel：有就带「结算账户」（后端建单接口不收，保存时紧跟一次 /docs/update 写 settle_account）；
 * transfer：转出 / 转入账户（后端存在 warehouse / warehouse_to 两列里，同旧版）。
 */
const cash = (o) => ({
  partnerMode: 'select',
  partnerKind: '',
  partnerLabel: '',
  accountLabel: '',
  transfer: false,
  owedLabel: '',
  writePerm: RECEIPT_WRITE_PERM,
  deny: '您的岗位无财务开单权限',
  tableKey: o.type,
  noteHint: '单据备注',
  ...o,
});

export const CASH_KINDS = {
  receipt: cash({
    type: 'receipt',
    menuId: 'receipt',
    title: '收款单',
    partnerKind: 'customer',
    partnerLabel: '客户',
    amtLabel: '收款金额',
    owedLabel: '应收',
    accountLabel: '收款账户',
    listPath: '/receipts',
    tableKey: 'receipts',
    routeName: 'Receipts',
    group: '销售管理',
    noteHint: '单据备注（如：转账 / 现金 / 微信）',
  }),
  payment: cash({
    type: 'payment',
    menuId: 'payment',
    title: '付款单',
    partnerKind: 'supplier',
    partnerLabel: '供应商',
    amtLabel: '付款金额',
    owedLabel: '应付',
    accountLabel: '付款账户',
    listPath: '/payments',
    tableKey: 'payments',
    routeName: 'Payments',
    group: '进货管理',
    noteHint: '单据备注（如：转账 / 现金 / 承兑）',
  }),
  other_expense: cash({
    type: 'other_expense',
    menuId: 'other_expense',
    title: '其他费用单',
    partnerMode: 'text',
    partnerLabel: '收款方',
    amtLabel: '费用金额',
    accountLabel: '付款账户',
    listPath: '/finance/other-expense',
    routeName: 'OtherExpense',
    group: '财务管理',
    noteHint: '费用说明（如：运费 / 办公费 / 差旅）',
  }),
  other_income: cash({
    type: 'other_income',
    menuId: 'other_income',
    title: '其他收入单',
    partnerMode: 'text',
    partnerLabel: '付款方',
    amtLabel: '收入金额',
    accountLabel: '收款账户',
    listPath: '/finance/other-income',
    routeName: 'OtherIncome',
    group: '财务管理',
    noteHint: '收入说明（如：废料处理 / 补贴）',
  }),
  transfer: cash({
    type: 'transfer',
    menuId: 'transfer',
    title: '账户转款单',
    partnerMode: 'none',
    amtLabel: '转款金额',
    transfer: true,
    listPath: '/finance/transfer',
    routeName: 'Transfer',
    group: '财务管理',
    noteHint: '转款说明（如：现金存银行）',
  }),
};
export const cashKind = (k) => CASH_KINDS[k] || CASH_KINDS.receipt;

export function blankReceipt({ user = '', today = '' } = {}) {
  return { id: 0, docNo: '', status: '', statusLabel: '', phase: 'draft', partner: '', docDate: today, amount: 0, remark: '', salesperson: user, account: '', accountFrom: '', accountTo: '' };
}

/** GET /api/erp/docs/{id} 的 doc → 表单对象 */
export function normalizeReceipt(raw) {
  const d = asObj(raw);
  const label = orderStatusLabel(d.status, d.gjp_state);
  return {
    id: d.id == null ? 0 : d.id,
    docNo: str(d.doc_no),
    status: str(d.status),
    statusLabel: label,
    phase: orderPhase(label),
    partner: str(d.partner_name),
    docDate: str(d.doc_date).slice(0, 10),
    amount: num(d.total_amt),
    remark: cleanRemark(d.remark),
    salesperson: str(d.salesperson) || str(d.created_by),
    account: str(d.settle_account) || str(d.account),
    accountFrom: str(d.warehouse),
    accountTo: str(d.warehouse_to),
  };
}

/** 仅草稿可改（后端 update_draft_document 只认 draft）且有财务开单权限 */
export function receiptEditability(rec, canWrite, kind = 'receipt') {
  const K = cashKind(kind);
  if (rec.id && rec.phase !== 'draft') return { editable: false, reason: `「${rec.statusLabel}」${K.title}不能直接修改，如需更正请在列表里「红冲」` };
  if (!canWrite) return { editable: false, reason: K.deny };
  return { editable: true, reason: '' };
}

export function validateReceipt(form, kind = 'receipt') {
  const K = cashKind(kind);
  const errors = { partner: '', amount: '', accountFrom: '', accountTo: '' };
  if (K.partnerMode === 'select' && !str(form.partner).trim()) errors.partner = `请选择${K.partnerLabel}`;
  if (!(num(form.amount) > 0)) errors.amount = `请填写大于 0 的${K.amtLabel}`;
  if (K.transfer) {
    const from = str(form.accountFrom).trim();
    const to = str(form.accountTo).trim();
    if (!from) errors.accountFrom = '请选择转出账户';
    if (!to) errors.accountTo = '请选择转入账户';
    if (from && to && from === to) errors.accountTo = '转入账户不能和转出账户相同';
  }
  const messages = Object.values(errors).filter(Boolean);
  return { ok: messages.length === 0, errors, messages };
}

/**
 * 新单 → POST /api/erp/docs（type=receipt；后端按创建当天记业务日期）；
 * 草稿 → POST /api/erp/docs/update（可改往来 / 金额 / 备注 / 业务日期）。
 */
export function toReceiptPayload(form, kind = 'receipt') {
  const common = { partner: str(form.partner).trim(), amount: num(form.amount), note: str(form.remark).trim() };
  if (form.id) return { path: '/api/erp/docs/update', body: { id: form.id, doc_date: str(form.docDate).slice(0, 10), ...common } };
  return { path: '/api/erp/docs', body: { type: cashKind(kind).type, salesperson: str(form.salesperson).trim(), ...common } };
}

/**
 * 后端建单接口（cashish 分支）只收 往来 / 金额 / 备注，不收结算账户 / 转出转入账户；这些要靠 /docs/update 补写。
 * 返回要补写的字段（没有就 null）。往来方非「选择」模式也补写，避免后端把空往来填成「未命名往来」。
 */
export function toReceiptExtra(form, kind = 'receipt') {
  const K = cashKind(kind);
  const extra = {};
  if (K.partnerMode !== 'select') extra.partner = K.partnerMode === 'text' ? str(form.partner).trim() : '';
  if (K.accountLabel) extra.settle_account = str(form.account).trim();
  if (K.transfer) {
    extra.warehouse = str(form.accountFrom).trim();
    extra.warehouse_to = str(form.accountTo).trim();
  }
  return Object.keys(extra).length ? extra : null;
}

export const snapshotReceipt = (f) => JSON.stringify([f.id, f.partner, f.docDate, num(f.amount), f.remark, f.account, f.accountFrom, f.accountTo]);
