// 只读单据列表（库存业务：移仓单 / 盘点单 / 库存调整单 / 其他入库单 / 其他出库单）的纯函数适配层（无依赖，可 node --test）。
// 后端：`/api/erp/docs?type=…` 列表、`/api/erp/docs/{id}` 详情。新建 / 修改仍走旧版「+」内嵌面板，本页只查看。
import { cleanRemark, orderPhase, orderStatusLabel } from './saleOrder.js';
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
  }),
  stock_adjust: base({
    type: 'stock_adjust',
    title: '库存调整单',
    listPath: '/stock/adjust',
    routeName: 'StockAdjust',
    whLabel: '调整仓库',
    qtyLabel: '调整数量',
  }),
  other_in: base({
    type: 'other_in',
    title: '其他入库单',
    listPath: '/stock/other-in',
    routeName: 'OtherIn',
    whLabel: '入库仓库',
    qtyLabel: '入库数量',
  }),
  other_out: base({
    type: 'other_out',
    title: '其他出库单',
    listPath: '/stock/other-out',
    routeName: 'OtherOut',
    whLabel: '出库仓库',
    qtyLabel: '出库数量',
  }),
};

export const readKind = (k) => READ_KINDS[k] || READ_KINDS.stock_transfer;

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
  const p = { type, limit };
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
