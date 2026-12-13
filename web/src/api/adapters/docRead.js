// 只读单据列表（库存业务：移仓单 / 盘点单 / 库存调整单 / 其他入库单 / 其他出库单）的纯函数适配层（无依赖，可 node --test）。
// 后端：`/api/erp/docs?type=…` 列表、`/api/erp/docs/{id}` 详情。新建 / 修改仍走旧版「+」内嵌面板，本页只查看。
import { DOC_KINDS, cleanRemark, orderPhase, orderStatusLabel, stripTag } from './saleOrder.js';
import { CASH_KINDS } from './receipt.js';
import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

const base = (o) => ({
  amtLabel: '金额',
  hasTo: false,
  lineExtra: false,
  tableKey: o.type,
  group: '库存管理',
  statusOptions: [
    { value: 'draft', label: '草稿' },
    { value: 'posted', label: '已过账' },
    { value: 'red', label: '已红冲' },
  ],
  ...o,
});

export const READ_KINDS = {
  stock_transfer: base({
    type: 'stock_transfer',
    title: '移仓单',
    listPath: '/stock/transfer',
    routeName: 'StockTransfer',
    whLabel: '调出仓库',
    hasTo: true,
    qtyLabel: '调拨数量',
    editKind: 'stock_transfer',
  }),
  stock_check: base({
    type: 'stock_check',
    title: '盘点单',
    listPath: '/stock/check',
    routeName: 'StockCheck',
    whLabel: '盘点仓库',
    qtyLabel: '盘点数量',
    lineExtra: true,
    editKind: 'stock_check',
  }),
  stock_adjust: base({
    type: 'stock_adjust',
    title: '库存调整单',
    listPath: '/stock/adjust',
    routeName: 'StockAdjust',
    whLabel: '调整仓库',
    qtyLabel: '调整数量',
    editKind: 'stock_adjust',
  }),
  // 拆装单 / 分量盘点单：库存调整单 / 盘点单 + 备注标签（tag），列表在前端按标签挑出来
  asm_doc: base({
    type: 'stock_adjust',
    tag: '[拆装]',
    tableKey: 'asm_doc',
    title: '拆装单',
    group: '组装',
    listPath: '/assembly/doc',
    routeName: 'AsmDoc',
    whLabel: '拆装仓库',
    qtyLabel: '拆装数量',
    amtLabel: '拆装成本',
    editKind: 'asm_doc',
  }),
  batch_check: base({
    type: 'stock_check',
    tag: '[分量盘点]',
    tableKey: 'batch_check',
    title: '分量盘点单',
    listPath: '/stock/batch-check',
    routeName: 'BatchCheck',
    whLabel: '盘点仓库',
    qtyLabel: '盘点数量',
    editKind: 'batch_check',
  }),
  other_in: base({
    type: 'other_in',
    title: '其他入库单',
    listPath: '/stock/other-in',
    routeName: 'OtherIn',
    whLabel: '入库仓库',
    qtyLabel: '入库数量',
    editKind: 'other_in',
  }),
  other_out: base({
    type: 'other_out',
    title: '其他出库单',
    listPath: '/stock/other-out',
    routeName: 'OtherOut',
    whLabel: '出库仓库',
    qtyLabel: '出库数量',
    editKind: 'other_out',
  }),
};

// 经营历程：全部单据类型混排的只读时间线（/api/erp/docs 不带 type），点行按单据类型进对应页面
READ_KINDS.history = base({
  type: '',
  tableKey: 'history',
  title: '经营历程',
  listPath: '/history',
  routeName: 'DocHistory',
  whLabel: '仓库',
  qtyLabel: '数量',
  amtLabel: '金额',
  group: '财务管理',
  allTypes: true,
});

// 业务草稿：全部类型里还没过账的（status=draft），点行进对应单据
READ_KINDS.drafts = base({
  type: '',
  tableKey: 'drafts',
  title: '业务草稿',
  listPath: '/drafts',
  routeName: 'DocDrafts',
  whLabel: '仓库',
  qtyLabel: '数量',
  amtLabel: '金额',
  group: '报表中心',
  allTypes: true,
  forceStatus: 'draft',
  statusOptions: [],
});

export const readKind = (k) => READ_KINDS[k] || READ_KINDS.stock_transfer;

/** 经营历程里的单据类型短名（后端 type_label 带括号说明，列表里太长） */
export const DOC_SHORT = {
  so: '销售订单', po: '进货订单', outbound: '销售单', inbound: '进货单', sales_return: '销售退货单', purchase_return: '进货退货单',
  receipt: '收款单', payment: '付款单', pre_receipt: '预收款单', pre_payment: '预付款单', writeoff: '核销单',
  other_expense: '其他费用单', other_income: '其他收入单', voucher: '会计凭证', transfer: '账户转款单', acct_adjust: '账户调整单',
  other_in: '其他入库单', other_out: '其他出库单', stock_transfer: '移仓单', stock_check: '盘点单', stock_adjust: '库存调整单',
  opening_stock: '期初库存单', opening_ar: '期初应收单', opening_ap: '期初应付单',
};

/** 经营历程的「类别」筛选：把 20+ 种单据类型收成 5 类 */
export const HISTORY_CATS = [
  { value: 'order', label: '订单', types: ['so', 'po'] },
  { value: 'trade', label: '进货 / 销售', types: ['inbound', 'outbound'] },
  { value: 'return', label: '退货', types: ['sales_return', 'purchase_return'] },
  { value: 'cash', label: '资金', types: ['receipt', 'payment', 'pre_receipt', 'pre_payment', 'writeoff', 'other_expense', 'other_income', 'voucher', 'transfer', 'acct_adjust'] },
  { value: 'stock', label: '库存', types: ['other_in', 'other_out', 'stock_transfer', 'stock_check', 'stock_adjust'] },
];
export const docInCat = (docType, cat) => !cat || (HISTORY_CATS.find((c) => c.value === cat) || { types: [] }).types.includes(docType);

/** 点一行去哪：开单类有详情页（带 id）；资金类 / 库存业务类没有按 id 的页面，去它们的列表；其余返回 '' */
export function docOpenPath(docType, id) {
  if (DOC_KINDS[docType] && DOC_KINDS[docType].listPath) return `${DOC_KINDS[docType].listPath}/${id}`;
  const cash = Object.values(CASH_KINDS).find((k) => k.type === docType);
  if (cash) return cash.listPath;
  const read = Object.values(READ_KINDS).find((k) => k.type === docType && k.type);
  return read ? read.listPath : '';
}

export function normalizeReadRow(raw) {
  const r = asObj(raw);
  const label = orderStatusLabel(r.status, r.gjp_state);
  return {
    id: r.id == null ? null : r.id,
    docNo: str(r.doc_no),
    docDate: str(r.doc_date).slice(0, 10),
    status: str(r.status),
    statusLabel: label,
    phase: orderPhase(label),
    warehouse: str(r.warehouse),
    warehouseTo: str(r.warehouse_to),
    totalQty: num(r.total_qty),
    totalAmt: num(r.total_amt),
    createdBy: str(r.created_by),
    remark: cleanRemark(r.remark),
    hint: str(r.product_hint),
    docType: str(r.doc_type),
    typeLabel: DOC_SHORT[str(r.doc_type)] || str(r.type_label) || str(r.doc_type),
  };
}

export function normalizeReadLine(raw) {
  const l = asObj(raw);
  return {
    key: `${l.id == null ? '' : l.id}|${str(l.sku)}`,
    sku: str(l.sku),
    name: str(l.product_name || l.name),
    unit: str(l.unit),
    qty: num(l.qty),
    bookQty: num(l.book_qty),
    diff: num(l.qty) - num(l.book_qty),
    price: num(l.price),
    amount: num(l.amount),
    warehouse: str(l.warehouse),
    note: str(l.note),
  };
}

/** GET /api/erp/docs/{id} 的 doc → 详情弹窗数据 */
export function normalizeReadDetail(raw) {
  const d = asObj(raw);
  const row = normalizeReadRow(d);
  return {
    ...row,
    typeLabel: str(d.type_label),
    docType: str(d.doc_type),
    confirmedBy: str(d.confirmed_by),
    lines: objList(d.lines).map(normalizeReadLine),
  };
}

/** 列表查询参数：日期区间 / 状态 / 关键字 */
export function readParams({ range, status, q, limit = 2000, type } = {}) {
  const p = { limit };
  if (type) p.type = type;
  if (Array.isArray(range) && range[0]) p.d0 = range[0];
  if (Array.isArray(range) && range[1]) p.d1 = range[1];
  if (status) p.status = str(status);
  if (str(q).trim()) p.q = str(q).trim();
  return p;
}

export function summarizeRead(rows) {
  let qty = 0;
  let amt = 0;
  for (const r of rows || []) {
    qty += r.totalQty;
    amt += r.totalAmt;
  }
  return { count: (rows || []).length, totalQty: Math.round(qty * 10000) / 10000, totalAmt: Math.round(amt * 100) / 100 };
}
