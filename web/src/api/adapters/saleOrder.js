// 销售订单：后端字段 <-> 前端字段 的纯函数适配层（无依赖，可 node --test）。
// 后端：zezong/erp_api.py `/api/erp/docs*`（type=so），存储 zezong/erp_store.py documents / document_lines。
import { calcLineAmount, calcNetPrice, calcTotals, isValidLine, normDiscount, round2 } from '../../utils/calc.js';

export const DOC_TYPE = 'so';
export const WRITE_PERM = 'erp.sales.write';

/**
 * 开单类单据（订单 + 进货单 / 销售单 / 两种退货单）共用同一套列表 + 开单页，差异收在这里：
 * 单据类型、权限、往来方（客户 / 供应商）、默认取价（销售价 / 采购价）、路由与文案。
 * order=true 的是订单（可弃审、不可红冲）；其余是正式单（不可弃审，已过账更正走「红冲」）。
 */
const kind = (o) => ({
  order: false,
  recall: false,
  noun: o.title,
  qtyLabel: '数量',
  amtLabel: '金额',
  addText: `新增${o.title}`,
  tableKey: o.type,
  listPath: o.listPath,
  newPath: `${o.listPath}/new`,
  statusOptions: [
    { value: 'draft', label: '草稿' },
    { value: 'posted', label: '已过账' },
    { value: 'red', label: '已红冲' },
  ],
  ...o,
});

export const DOC_KINDS = {
  so: {
    type: 'so',
    title: '销售订单',
    order: true,
    recall: true,
    noun: '订单',
    writePerm: WRITE_PERM,
    partnerKind: 'customer',
    partnerLabel: '客户',
    whLabel: '出库仓库',
    perLabel: '业务员',
    qtyLabel: '订货数量',
    amtLabel: '订货金额',
    paidLabel: '收款金额',
    priceKey: 'price',
    priceSide: 'sell',
    listPath: '/sales/orders',
    newPath: '/sales/orders/new',
    tableKey: 'sale-orders',
    addText: '新增订单',
    convertTo: 'outbound',
    convertText: '转销售单',
    deny: '您的岗位无销售开单权限',
    routeName: 'SalesOrders',
    group: '销售管理',
    statusOptions: [
      { value: 'draft', label: '草稿' },
      { value: 'posted', label: '已过账' },
      { value: 'partial', label: '部分调用' },
      { value: 'done', label: '已完成' },
    ],
  },
  po: {
    type: 'po',
    title: '进货订单',
    order: true,
    recall: true,
    noun: '订单',
    writePerm: 'erp.purchase.write',
    partnerKind: 'supplier',
    partnerLabel: '供应商',
    whLabel: '入库仓库',
    perLabel: '经手人',
    qtyLabel: '订货数量',
    amtLabel: '订货金额',
    paidLabel: '付款金额',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/purchase/orders',
    newPath: '/purchase/orders/new',
    tableKey: 'purchase-orders',
    addText: '新增订单',
    convertTo: 'inbound',
    convertText: '转进货单',
    deny: '您的岗位无进货开单权限',
    routeName: 'PurchaseOrders',
    group: '进货管理',
    statusOptions: [
      { value: 'draft', label: '草稿' },
      { value: 'posted', label: '已过账' },
      { value: 'partial', label: '部分调用' },
      { value: 'done', label: '已完成' },
    ],
  },
  inbound: kind({
    type: 'inbound',
    title: '进货单',
    writePerm: 'erp.purchase.receive',
    partnerKind: 'supplier',
    partnerLabel: '供应商',
    whLabel: '入库仓库',
    perLabel: '经手人',
    amtLabel: '进货金额',
    paidLabel: '付款金额',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/purchase/inbound',
    deny: '您的岗位无进货入库权限',
    routeName: 'Inbound',
    group: '进货管理',
  }),
  purchase_return: kind({
    type: 'purchase_return',
    title: '进货退货单',
    writePerm: 'erp.purchase.receive',
    partnerKind: 'supplier',
    partnerLabel: '供应商',
    whLabel: '出库仓库',
    perLabel: '经手人',
    amtLabel: '退货金额',
    paidLabel: '收款金额',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/purchase/returns',
    deny: '您的岗位无进货退货权限',
    routeName: 'PurchaseReturns',
    group: '进货管理',
  }),
  outbound: kind({
    type: 'outbound',
    title: '销售单',
    writePerm: 'erp.sales.ship',
    partnerKind: 'customer',
    partnerLabel: '客户',
    whLabel: '出库仓库',
    perLabel: '业务员',
    amtLabel: '销售金额',
    paidLabel: '收款金额',
    priceKey: 'price',
    priceSide: 'sell',
    listPath: '/sales/outbound',
    deny: '您的岗位无销售出库权限',
    routeName: 'Outbound',
    group: '销售管理',
  }),
  // 移仓单：没有往来方 / 单价，多一个「调入仓库」；已过账不能红冲，只能删除（后端先反冲库存再删）。只有开单页，列表在库存业务只读列表里
  stock_transfer: kind({
    type: 'stock_transfer',
    title: '移仓单',
    editOnly: true,
    noPartner: true,
    noPrice: true,
    toWarehouse: true,
    deletePosted: true,
    writePerm: 'erp.stock_moves.write',
    partnerKind: '',
    partnerLabel: '',
    whLabel: '调出仓库',
    toWhLabel: '调入仓库',
    perLabel: '经手人',
    qtyLabel: '调拨数量',
    amtLabel: '金额',
    paidLabel: '',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/stock/transfer',
    deny: '您的岗位无移仓权限',
    routeName: 'StockTransfer',
    group: '库存管理',
  }),
  // 其他入库 / 其他出库 / 库存调整单：没有往来方（后端会记成「未命名往来」），库存业务只有开单页，列表在库存业务只读列表里。
  // 已过账走「红冲」（后端支持）；库存调整单数量可正可负（正 = 调增，负 = 调减），数量 0 的行后端会丢弃
  other_in: kind({
    type: 'other_in',
    title: '其他入库单',
    editOnly: true,
    noPartner: true,
    writePerm: 'erp.inventory.write',
    partnerKind: '',
    partnerLabel: '',
    whLabel: '入库仓库',
    perLabel: '经手人',
    qtyLabel: '入库数量',
    amtLabel: '入库金额',
    paidLabel: '',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/stock/other-in',
    deny: '您的岗位无库存业务权限',
    routeName: 'OtherIn',
    group: '库存管理',
  }),
  other_out: kind({
    type: 'other_out',
    title: '其他出库单',
    editOnly: true,
    noPartner: true,
    noPrice: true,
    writePerm: 'erp.inventory.write',
    partnerKind: '',
    partnerLabel: '',
    whLabel: '出库仓库',
    perLabel: '经手人',
    qtyLabel: '出库数量',
    amtLabel: '出库金额',
    paidLabel: '',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/stock/other-out',
    deny: '您的岗位无库存业务权限',
    routeName: 'OtherOut',
    group: '库存管理',
  }),
  stock_adjust: kind({
    type: 'stock_adjust',
    title: '库存调整单',
    editOnly: true,
    noPartner: true,
    signedQty: true,
    writePerm: 'erp.inventory.write',
    partnerKind: '',
    partnerLabel: '',
    whLabel: '调整仓库',
    perLabel: '经手人',
    qtyLabel: '调整数量',
    amtLabel: '调整金额',
    paidLabel: '',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/stock/adjust',
    deny: '您的岗位无库存业务权限',
    routeName: 'StockAdjust',
    group: '库存管理',
  }),
  // 盘点单：数量 = 实盘数量；过账瞬间后端以库存表为准重算账面数并按差额调库存（盘盈入 / 盘亏出）。
  // 实盘数量允许 0（盘到没有了），必须填；已过账不能红冲，只能「删除」（后端先反冲库存再删）
  stock_check: kind({
    type: 'stock_check',
    title: '盘点单',
    editOnly: true,
    noPartner: true,
    stocktake: true,
    deletePosted: true,
    writePerm: 'erp.stocktake.write',
    partnerKind: '',
    partnerLabel: '',
    whLabel: '盘点仓库',
    perLabel: '经手人',
    qtyLabel: '实盘数量',
    amtLabel: '盘点金额',
    paidLabel: '',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/stock/check',
    deny: '您的岗位无盘点权限',
    routeName: 'StockCheck',
    group: '库存管理',
  }),
  // 拆装单：库存调整单 + 备注标签 [拆装]（拆装单统计就是按这个标签统计的）。拆出的原料填负数、装出的成品填正数
  asm_doc: kind({
    type: 'stock_adjust',
    tag: '[拆装]',
    title: '拆装单',
    editOnly: true,
    noPartner: true,
    signedQty: true,
    writePerm: 'erp.inventory.write',
    partnerKind: '',
    partnerLabel: '',
    whLabel: '拆装仓库',
    perLabel: '经手人',
    qtyLabel: '拆装数量',
    amtLabel: '拆装成本',
    paidLabel: '',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/assembly/doc',
    deny: '您的岗位无库存业务权限',
    routeName: 'AsmDoc',
    tableKey: 'asm_doc',
    group: '组装',
  }),
  // 分量盘点单：盘点单 + 备注标签 [分量盘点]（只盘录入的这部分商品，口径同盘点单：过账按账面差额调库存）
  batch_check: kind({
    type: 'stock_check',
    tag: '[分量盘点]',
    title: '分量盘点单',
    editOnly: true,
    noPartner: true,
    stocktake: true,
    deletePosted: true,
    writePerm: 'erp.stocktake.write',
    partnerKind: '',
    partnerLabel: '',
    whLabel: '盘点仓库',
    perLabel: '经手人',
    qtyLabel: '实盘数量',
    amtLabel: '盘点金额',
    paidLabel: '',
    priceKey: 'cost',
    priceSide: 'buy',
    listPath: '/stock/batch-check',
    deny: '您的岗位无盘点权限',
    routeName: 'BatchCheck',
    tableKey: 'batch_check',
    group: '库存管理',
  }),
  sales_return: kind({
    type: 'sales_return',
    title: '销售退货单',
    writePerm: 'erp.sales.return',
    partnerKind: 'customer',
    partnerLabel: '客户',
    whLabel: '退入仓库',
    perLabel: '业务员',
    amtLabel: '退货金额',
    paidLabel: '退款金额',
    priceKey: 'price',
    priceSide: 'sell',
    listPath: '/sales/returns',
    deny: '您的岗位无销售退货权限',
    routeName: 'SalesReturns',
    group: '销售管理',
  }),
};

export const docKind = (k) => DOC_KINDS[k] || DOC_KINDS.so;
/** 列表一次最多取多少张：后端 /api/erp/docs 只认 limit（无 offset/total），分页在前端做 */
export const LIST_LIMIT = 2000;

import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

/* ───────── 状态 ───────── */

export const STATUS_OPTIONS = [
  { value: '', label: '全部状态' },
  { value: 'draft', label: '草稿' },
  { value: 'posted', label: '已过账' },
  { value: 'partial', label: '部分调用' },
  { value: 'done', label: '已完成' },
];

/**
 * 订单状态文案，口径同旧 gjp_web.js statusText（订单分支）：
 * 作废 → 已红冲；gjp_state 优先；否则按 status 映射。
 * 例外：status=draft 一律「草稿」——后端只允许草稿改单，不能被残留的 gjp_state 带偏。
 */
export function orderStatusLabel(status, gjpState) {
  const s = str(status).trim();
  const gs = str(gjpState).trim();
  if (s === 'draft') return '草稿';
  if (gs === '已作废' || s === 'void') return '已红冲';
  if (gs === '已红冲' || gs === '红冲单') return gs === '红冲单' ? '红冲单' : '已红冲';
  if (gs) return gs;
  const map = { confirmed: '已过账', posted: '已过账', partial: '部分调用', done: '已完成', completed: '已完成' };
  return map[s] || s || '草稿';
}

/** 状态 → 阶段（决定能做什么、用哪种 Tag） */
export function orderPhase(label) {
  if (label === '草稿') return 'draft';
  if (label === '已过账') return 'posted';
  if (label === '部分调用') return 'partial';
  if (label === '已完成' || label === '全部调用' || label === '已结算') return 'done';
  if (label === '已红冲' || label === '红冲单') return 'void';
  return 'other';
}

/** 阶段 → DESIGN.md 状态语义色：草稿灰 / 已过账橙 / 部分调用蓝 / 已完成绿 */
export const PHASE_TONE = { draft: 'muted', posted: 'warn', partial: 'info', done: 'success', void: 'muted', other: 'muted' };

/* ───────── 列表 ───────── */

export function normalizeOrderRow(raw) {
  const r = asObj(raw);
  const label = orderStatusLabel(r.status, r.gjp_state);
  return {
    id: r.id == null ? null : r.id,
    docNo: str(r.doc_no),
    docDate: str(r.doc_date).slice(0, 10),
    remark: cleanRemark(r.remark),
    status: str(r.status),
    statusLabel: label,
    phase: orderPhase(label),
    partner: str(r.partner_name),
    totalAmt: num(r.total_amt),
    totalQty: num(r.total_qty),
    warehouse: str(r.warehouse),
    salesperson: str(r.salesperson) || str(r.created_by),
    paidAmt: num(r.paid_amt != null ? r.paid_amt : r.deposit_amt),
    createdBy: str(r.created_by),
    canConvert: !!r.can_convert,
    settleAccount: str(r.settle_account),
    warehouseTo: str(r.warehouse_to),
  };
}

/** 列表查询参数：日期区间 / 客户 / 状态 / 关键字；status 值见 STATUS_OPTIONS */
export function listParams({ range, partner, status, q, limit = LIST_LIMIT, type = DOC_TYPE } = {}) {
  const p = { type, limit };
  if (Array.isArray(range) && range[0]) p.d0 = range[0];
  if (Array.isArray(range) && range[1]) p.d1 = range[1];
  if (str(partner).trim()) p.partner = str(partner).trim();
  if (status) p.status = str(status);
  if (str(q).trim()) p.q = str(q).trim();
  return p;
}

/**
 * 服务端分页查询参数：筛选同 listParams；offset / limit 取一页，sort / order 走后端白名单（列 prop 同 SORT_GET），
 * warehouses = 仓库多选（逗号分隔，精确匹配）。没有 sort 的列 / 方向不传。
 */
export function pageParams(filters = {}, { offset = 0, limit = 50, sort = '', order = '', warehouses = [] } = {}) {
  const p = { ...listParams({ ...filters, limit }), offset: Math.max(0, Number(offset) || 0) };
  if (sort && SORT_GET[sort] && (order === 'asc' || order === 'desc')) {
    p.sort = sort;
    p.order = order;
  }
  const wh = (Array.isArray(warehouses) ? warehouses : []).map((w) => str(w).trim()).filter(Boolean);
  if (wh.length) p.warehouses = wh.join(',');
  return p;
}

const SORT_GET = {
  docNo: (r) => r.docNo,
  docDate: (r) => r.docDate,
  remark: (r) => r.remark,
  statusLabel: (r) => r.statusLabel,
  partner: (r) => r.partner,
  totalAmt: (r) => r.totalAmt,
  warehouse: (r) => r.warehouse,
  salesperson: (r) => r.salesperson,
  totalQty: (r) => r.totalQty,
  paidAmt: (r) => r.paidAmt,
};

const collator = new Intl.Collator('zh-CN');

/**
 * 前端排序（拿到的是整批数据，所以对全部行排而不是只排当前页）；order: 'asc'|'desc'|''。稳定排序。
 * 先把排序键取出来再排：2000+ 行时避免比较函数里反复取值/建 Collator。
 */
export function sortRows(rows, prop, order) {
  const get = SORT_GET[prop];
  if (!get || (order !== 'asc' && order !== 'desc') || !Array.isArray(rows)) return rows;
  const dir = order === 'desc' ? -1 : 1;
  const keyed = rows.map((r, i) => ({ r, i, k: get(r) }));
  const numeric = keyed.length > 0 && keyed.every((x) => typeof x.k === 'number');
  keyed.sort((a, b) => (numeric ? a.k - b.k : collator.compare(a.k, b.k)) * dir || a.i - b.i);
  return keyed.map((x) => x.r);
}

export function paginate(rows, page, pageSize) {
  if (!Array.isArray(rows)) return [];
  const size = Math.max(1, Number(pageSize) || 50);
  const p = Math.max(1, Number(page) || 1);
  return rows.slice((p - 1) * size, p * size);
}

/** 列表合计（当前筛选的全部行，不只当前页；口径同旧壳「合计（当前筛选 N 张）」） */
export function summarize(rows) {
  rows = Array.isArray(rows) ? rows : [];
  let qty = 0;
  let amt = 0;
  let paid = 0;
  for (const r of rows || []) {
    qty += r.totalQty;
    amt += r.totalAmt;
    paid += r.paidAmt;
  }
  return { count: rows.length, totalQty: qty, totalAmt: round2(amt), paidAmt: round2(paid) };
}

/* ───────── 详情 / 表单 ───────── */

/** update_draft_document 每次会往备注里追加 "[改单 by …]"，旧壳读回时剔除，这里同口径 */
export function cleanRemark(v) {
  return str(v).replace(/\n?\[改单 by[^\]]*\]/g, '').replace(/\n?\[弃审 @[^\]]*\]/g, '').trim();
}

let seq = 0;
export function blankLine() {
  seq += 1;
  return {
    key: `l${seq}`,
    productId: null,
    sku: '',
    name: '',
    unit: '',
    qty: 0,
    price: 0,
    discount: 1,
    isGift: false,
    note: '',
    bookQty: null,
  };
}

export function normalizeLine(raw) {
  const l = asObj(raw);
  seq += 1;
  return {
    key: `l${seq}`,
    productId: l.product_id == null || !Number.isFinite(Number(l.product_id)) ? null : Number(l.product_id),
    sku: str(l.sku),
    name: str(l.product_name || l.name),
    unit: str(l.unit),
    qty: num(l.qty),
    price: num(l.price),
    discount: l.discount == null ? 1 : normDiscount(l.discount),
    isGift: !!num(l.is_gift),
    note: str(l.note),
    bookQty: l.book_qty == null ? null : num(l.book_qty),
  };
}

export function blankOrder({ user = '', today = '' } = {}) {
  return {
    id: 0,
    docNo: '',
    status: '',
    statusLabel: '',
    phase: 'draft',
    partner: '',
    docDate: today,
    salesperson: user,
    warehouse: '默认仓',
    warehouseTo: '',
    remark: '',
    lines: [blankLine()],
    canUnaudit: false,
    canForceDelete: false,
    childBillNos: [],
  };
}

/** GET /api/erp/docs/{id} 的 doc → 表单对象 */
export function normalizeOrderDetail(raw) {
  const d = asObj(raw);
  const label = orderStatusLabel(d.status, d.gjp_state);
  const lines = objList(d.lines).map(normalizeLine);
  return {
    id: d.id == null ? 0 : d.id,
    docNo: str(d.doc_no),
    status: str(d.status),
    statusLabel: label,
    phase: orderPhase(label),
    partner: str(d.partner_name),
    docDate: str(d.doc_date).slice(0, 10),
    salesperson: str(d.salesperson) || str(d.salesman) || str(d.created_by),
    warehouse: str(d.warehouse) || '默认仓',
    warehouseTo: str(d.warehouse_to),
    remark: cleanRemark(d.remark),
    lines: lines.length ? lines : [blankLine()],
    canUnaudit: !!d.can_unaudit,
    canForceDelete: !!d.can_force_delete,
    canConvert: !!d.can_convert,
    convertRemaining: num(d.convert_remaining_qty),
    childBillNos: Array.isArray(d.child_bill_nos) ? d.child_bill_nos.map(str) : [],
  };
}

/** 备注标签：拆装单 / 分量盘点单在后端就是「库存调整单 / 盘点单 + 备注标签」。显示时去掉标签，保存时补回 */
export const withTag = (remark, tag) => {
  const r = str(remark).trim();
  if (!tag || r.includes(tag)) return r;
  return r ? `${tag} ${r}` : tag;
};
export const stripTag = (remark, tag) => (tag ? str(remark).replace(tag, '').replace(/^\s+/, '').trim() : str(remark));

/**
 * 拆装成本分摊：拆出行（数量 < 0）的原料总成本 ÷ 装出行（数量 > 0）的总数量 = 成品单价。
 * 只改装出行的单价（不动拆出行）；没有拆出行 / 没有装出行时返回 null，让页面提示。
 */
export function allocateAsmCost(lines) {
  const rows = (lines || []).filter((l) => l.sku);
  const out = rows.filter((l) => num(l.qty) < 0);
  const made = rows.filter((l) => num(l.qty) > 0);
  const totalQty = made.reduce((s, l) => s + num(l.qty), 0);
  if (!out.length || !made.length || totalQty <= 0) return null;
  const cost = out.reduce((s, l) => s + Math.abs(num(l.qty)) * num(l.price), 0);
  const unit = Math.round((cost / totalQty) * 10000) / 10000;
  return { unitCost: unit, totalCost: Math.round(cost * 100) / 100, madeCount: made.length };
}

/** 表单是否可编辑：仅草稿（后端 update_draft_document 只认 draft）且有开单权限 */
export function editability(order, canWrite, kind = 'so') {
  const K = docKind(kind);
  if (order.id && order.phase !== 'draft') {
    return { editable: false, reason: `「${order.statusLabel}」${K.noun}不能直接修改，${K.recall ? '请先弃审' : K.deletePosted ? '如需撤销请删除本单（会反冲库存）' : '更正请用「红冲」'}` };
  }
  if (!canWrite) return { editable: false, reason: K.deny };
  return { editable: true, reason: '' };
}

/* ───────── 下拉数据 ───────── */

export function normalizePartner(raw) {
  const r = asObj(raw);
  return { id: r.id, name: str(r.name), contact: str(r.contact), phone: str(r.phone) };
}

export function normalizeWarehouse(raw) {
  const r = asObj(raw);
  return { name: str(r.name) };
}

export function normalizeSalesperson(raw) {
  const r = asObj(raw);
  return { name: str(r.name || r.salesperson) };
}

/** 下拉里需含「当前已选值」，否则编辑历史单据（客户/仓库/经手人已不在档案里）时下拉会显示成空白 */
export function withCurrent(options, current, make = (name) => ({ name })) {
  const list = (options || []).filter((o) => o.name);
  if (current && !list.some((o) => o.name === current)) return [make(current), ...list];
  return list;
}

/**
 * 整箱数量（按基本单位计）：取商品多单位里名字带「箱」且换算率 > 1 的那条；没有就是 0（快捷值里「整箱」置灰）。
 * 只做开单时的快捷数量，不改单位 / 换算 / 金额口径（后端仍按行上的 unit 与数量算）。
 */
export function boxQtyOf(units) {
  const hit = objList(units)
    .filter((u) => /箱|CTN/i.test(str(u.unit_name || u.name)) && num(u.rate) > 1)
    .sort((a, b) => num(b.rate) - num(a.rate))[0];
  return hit ? num(hit.rate) : 0;
}

export function normalizeProductHit(raw) {
  const p = asObj(raw);
  return {
    boxQty: boxQtyOf(p.units),
    id: p.id == null ? null : p.id,
    sku: str(p.sku),
    name: str(p.name),
    unit: str(p.unit),
    price: num(p.price),
    stock: num(p.stock_qty),
    barcode: str(p.barcode),
    memCode: str(p.mem_code),
    spec: str(p.spec),
    cost: num(p.cost),
  };
}

/** 扫码/回车直达：条码/货号/助记码完全相等优先；否则仅 1 条结果时取它；其余 null（让用户从下拉里选） */
export function matchScanCode(products, code) {
  const c = str(code).trim().toLowerCase();
  if (!c || !products || !products.length) return null;
  const hit = products.find((p) => [p.barcode, p.sku, p.memCode].some((x) => x && x.toLowerCase() === c));
  if (hit) return hit;
  return products.length === 1 ? products[0] : null;
}

/** 选中商品 → 回填行：货号/品名/单位/单价（销售价），数量为 0 时置 1（同旧壳 dnAddLine qty:1） */
export function applyProductToLine(line, p, priceKey = 'price', { blankQty = false } = {}) {
  line.productId = p.id == null ? null : Number(p.id);
  line.sku = p.sku;
  line.name = p.name;
  line.unit = p.unit || line.unit || 'PCS';
  line.price = num(p[priceKey]);
  line.boxQty = num(p.boxQty);
  // 盘点单：数量留空让人去数（默认 1 会把没盘的商品也记成实盘 1）
  if (!blankQty && !(num(line.qty) > 0)) line.qty = 1;
  return line;
}

/** 最近成交价：仅当行价为空或仍是档案价时覆盖（口径同旧壳 applyLastTradePrice），不覆盖手改价 */
export function pickLastPrice(currentPrice, catalogPrice, last) {
  const lastPrice = num(last && last.found ? last.price : 0);
  if (!(lastPrice > 0)) return null;
  const cur = num(currentPrice);
  const cat = num(catalogPrice);
  if (cur <= 0 || (cat > 0 && Math.abs(cur - cat) < 1e-6)) return lastPrice;
  return null;
}

/* ───────── 数量 / 单价步进与快捷值（窄屏开单） ───────── */

/** 数量快捷值：1 / 5 / 10 + 整箱（boxQty>0 才可用） */
export const QUICK_QTYS = [1, 5, 10];
export const QTY_STEP = 1;
export const PRICE_STEP = 0.1;

/** 当前值 ± 步长，不低于 min，按 4 位小数收口（避免 0.1+0.2 这类浮点尾巴） */
export function stepValue(current, delta, min = 0) {
  const next = Math.round((num(current) + num(delta)) * 10000) / 10000;
  return next < min ? min : next;
}

/* ───────── 盘点单：账面数 / 差异 / 导入全仓 ───────── */

/** 某仓库的账面库存：sku → 数量（fetchStock 的行；仓库空按默认仓） */
export function bookMapOf(stockRows, warehouse) {
  const wh = str(warehouse).trim() || '默认仓';
  const m = new Map();
  for (const r of stockRows || []) {
    if ((str(r.warehouse) || '默认仓') === wh && r.sku) m.set(r.sku, num(r.qty));
  }
  return m;
}

/** 导入全仓：该仓所有账面 > 0 的商品，实盘数量先填账面数（盘点时只改有差异的），单价取成本均价 */
export function stocktakeImportLines(stockRows, warehouse) {
  const wh = str(warehouse).trim() || '默认仓';
  return (stockRows || [])
    .filter((r) => (str(r.warehouse) || '默认仓') === wh && r.sku && num(r.qty) > 0)
    .sort((a, b) => a.sku.localeCompare(b.sku, 'zh-CN'))
    .map((r) => ({ productId: r.productId == null ? null : Number(r.productId), sku: r.sku, name: str(r.name), unit: str(r.unit), qty: num(r.qty), price: num(r.cost), bookQty: num(r.qty) }));
}

/** 差异 = 实盘 − 账面（四位小数）；> 0 盘盈，< 0 盘亏 */
export const stocktakeDiff = (actual, book) => Math.round((num(actual) - num(book)) * 10000) / 10000;

/* ───────── 校验 / 保存 ───────── */

/**
 * 开单校验：客户必选；至少一行有效明细（选了商品且数量>0）。
 * 完全空白的行忽略；有数量没选商品、选了商品数量≤0、单价为负都报错并指明行号。
 */
export function validateOrder(form, partnerLabel = '客户', { noPartner = false, toWarehouse = false, signedQty = false, stocktake = false } = {}) {
  const errors = { partner: '', warehouseTo: '', lines: {}, general: '' };
  const messages = [];
  if (!noPartner && !str(form.partner).trim()) {
    errors.partner = `请选择${partnerLabel}`;
    messages.push(`请选择${partnerLabel}`);
  }
  if (toWarehouse) {
    const to = str(form.warehouseTo).trim();
    if (!to) errors.warehouseTo = '请选择调入仓库';
    else if (to === (str(form.warehouse).trim() || '默认仓')) errors.warehouseTo = '调入仓库不能和调出仓库相同';
    if (errors.warehouseTo) messages.push(errors.warehouseTo);
  }
  let valid = 0;
  (form.lines || []).forEach((l, i) => {
    const hasSku = !!str(l.sku).trim();
    const q = num(l.qty);
    let msg = '';
    if (!hasSku && q !== 0 && (signedQty || q > 0)) msg = '未选择商品';
    else if (hasSku && stocktake) msg = l.qty == null || l.qty === '' ? '请填写实盘数量（盘到没有了就填 0）' : q < 0 ? '实盘数量不能为负数' : '';
    else if (hasSku && (signedQty ? q === 0 : !(q > 0))) msg = signedQty ? '数量不能为 0（正数调增、负数调减）' : '数量必须大于 0';
    else if (hasSku && num(l.price) < 0) msg = '单价不能为负数';
    if (msg) {
      errors.lines[i] = msg;
      messages.push(`第 ${i + 1} 行${msg}`);
    } else if (isValidLine(l, stocktake ? 'count' : signedQty)) {
      valid += 1;
    }
  });
  if (!valid && !Object.keys(errors.lines).length) {
    errors.general = '请至少填写一行有效明细（选择商品并填写数量）';
    messages.push(errors.general);
  }
  return { ok: messages.length === 0, errors, messages };
}

/** 表单行 → 后端 lines：金额由前端按 数量×折后单价 算好后一并提交 */
export function toBackendLines(lines, warehouse, signed = false) {
  return (lines || []).filter((l) => isValidLine(l, signed)).map((l) => ({
    sku: l.sku,
    product_name: l.name || l.sku,
    unit: l.unit || 'PCS',
    qty: num(l.qty),
    price: num(l.price),
    discount: normDiscount(l.discount),
    discount_price: calcNetPrice(l.price, l.discount),
    amount: calcLineAmount(l),
    is_gift: l.isGift ? 1 : 0,
    warehouse: warehouse || '默认仓',
    note: str(l.note).trim(),
  }));
}

/**
 * 保存入参。新单 → POST /api/erp/docs（type=so，可带 salesperson）；
 * 已有草稿 → POST /api/erp/docs/update（后端 update 不处理 salesperson，故不发送）。
 */
export function toSavePayload(form, type = DOC_TYPE) {
  const body = {
    partner: str(form.partner).trim(),
    warehouse: str(form.warehouse).trim() || '默认仓',
    doc_date: str(form.docDate).slice(0, 10),
    note: str(form.remark).trim(),
    lines: toBackendLines(form.lines, str(form.warehouse).trim(), docKind(type).stocktake ? 'count' : !!docKind(type).signedQty),
  };
  if (docKind(type).toWarehouse) body.warehouse_to = str(form.warehouseTo).trim();
  if (form.id) return { path: '/api/erp/docs/update', body: { id: form.id, ...body } };
  return { path: '/api/erp/docs', body: { type, salesperson: str(form.salesperson).trim(), ...body } };
}

/** 表单快照（脏检查用）：只取会提交的字段，忽略行 key、下拉缓存等 */
export function snapshot(form) {
  return JSON.stringify({
    id: form.id,
    partner: form.partner,
    docDate: form.docDate,
    salesperson: form.salesperson,
    warehouse: form.warehouse,
    warehouseTo: form.warehouseTo,
    remark: form.remark,
    lines: (form.lines || [])
      .filter((l) => l.sku || num(l.qty) > 0 || str(l.note).trim())
      .map((l) => [l.sku, num(l.qty), num(l.price), str(l.note), num(l.discount)]),
  });
}

/* ───────── 订单转单（销售订单→销售单 / 进货订单→进货单） ───────── */

/** 后端按「货号，没有货号用品名」认行 */
export const convertKey = (line) => str(line.sku).trim() || str(line.name || line.product_name).trim();

/**
 * 转单对话框的行：取订单明细里有货号 / 品名的行，本次数量默认 = 订货数量
 * （后端按「订货 − 已转出」取小，所以默认值不会超转；部分转过的订单直接点确定就是转出全部剩余）。
 */
export function convertLines(lines) {
  return (lines || [])
    .filter((l) => convertKey(l) && num(l.qty) > 0)
    .map((l) => ({ key: convertKey(l), sku: str(l.sku), name: str(l.name), unit: str(l.unit), ordered: num(l.qty), qty: num(l.qty), price: num(l.price) }));
}

/** 对话框 → POST /api/erp/docs/convert 的 convert_qtys：同一货号多行合并，本次数量 ≤0 的不转，一行都没有返回 null */
export function toConvertQtys(lines) {
  const map = {};
  for (const l of lines || []) {
    const q = Math.max(0, num(l.qty));
    if (!(q > 0)) continue;
    map[l.key] = (map[l.key] || 0) + q;
  }
  return Object.keys(map).length ? map : null;
}

/* ───────── 审核（过账）确认链 ───────── */

/**
 * 后端 confirm 可能返回 {ok:false, need_confirm:kind, error:提示}（金额为 0 / 低于成本 / 负库存…），
 * 须用户确认后带 force_<kind>:true 重试。口径同旧壳 confirmDocWithOsGates。
 * confirmFn(flags) → 后端 JSON；ask(tip, kind) → Promise<boolean>。
 */
export async function runConfirmFlow(confirmFn, ask, maxRounds = 4) {
  const flags = {};
  for (let i = 0; i < maxRounds; i++) {
    const j = await confirmFn(flags);
    if (j && j.ok !== false) return j;
    const kind = j && j.need_confirm;
    if (!kind) throw new Error((j && j.error) || '审核失败');
    if (!(await ask((j && j.error) || '确认继续？', kind))) {
      const e = new Error('已取消审核');
      e.cancelled = true;
      throw e;
    }
    flags[`force_${kind}`] = true;
  }
  throw new Error('审核确认次数过多');
}

export { calcLineAmount, calcTotals };
