// 应收应付查询：客户对账 / 供应商对账 / 超期应收应付 的纯函数适配层（无依赖，可 node --test）。
// 后端：`/api/erp/partner-balances`（往来余额）、`/api/erp/docs`（对账明细）、`/api/erp/partner-aging`（超期按往来）、
// `/api/erp/overdue-bills`（超期按单据）。口径只认已过账（confirmed）单据：
//   客户应收 = 期初应收 + 销售单 − 销售退货 − 收款；供应商应付 = 期初应付 + 进货单 − 进货退货 − 付款。
import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';
import { matchKeyword } from '../../utils/tableSort.js';

const r2 = (n) => Math.round(n * 100) / 100;

export const RECON_KINDS = {
  customer: {
    kind: 'customer',
    title: '客户对账',
    partnerLabel: '客户',
    balanceLabel: '应收余额',
    debitLabel: '销售及期初',
    creditLabel: '回款及退货',
    debitTypes: ['outbound', 'opening_ar'],
    creditTypes: ['sales_return', 'receipt'],
    listPath: '/reports/customer-recon',
    routeName: 'CustomerRecon',
    tableKey: 'customer-recon',
    group: '销售管理',
  },
  supplier: {
    kind: 'supplier',
    title: '供应商对账',
    partnerLabel: '供应商',
    balanceLabel: '应付余额',
    debitLabel: '进货及期初',
    creditLabel: '付款及退货',
    debitTypes: ['inbound', 'opening_ap'],
    creditTypes: ['purchase_return', 'payment'],
    listPath: '/reports/supplier-recon',
    routeName: 'SupplierRecon',
    tableKey: 'supplier-recon',
    group: '进货管理',
  },
};
export const reconKind = (k) => RECON_KINDS[k] || RECON_KINDS.customer;

export const DOC_ZH = {
  outbound: '销售单',
  sales_return: '销售退货单',
  receipt: '收款单',
  opening_ar: '期初应收',
  inbound: '进货单',
  purchase_return: '进货退货单',
  payment: '付款单',
  opening_ap: '期初应付',
};

/* ───────── 往来余额（对账总表） ───────── */

export function normalizeBalanceRow(raw) {
  const r = asObj(raw);
  return {
    id: r.partner_id == null ? str(r.name) : r.partner_id,
    name: str(r.name).trim(),
    contact: str(r.contact),
    phone: str(r.phone),
    debit: num(r.debit),
    credit: num(r.credit),
    balance: num(r.balance),
  };
}

export const BALANCE_OPTIONS = [
  { value: 'owe', label: '有欠款' },
  { value: 'prepaid', label: '有预收 / 预付' },
];

/** 关键字（名称 / 联系人 / 电话）+ 余额状态（owe 余额>0；prepaid 余额<0） */
export function filterBalances(rows, { q = '', state = '' } = {}) {
  return (rows || []).filter(
    (r) =>
      matchKeyword(r, q, ['name', 'contact', 'phone']) &&
      (state !== 'owe' || r.balance > 0.005) &&
      (state !== 'prepaid' || r.balance < -0.005),
  );
}

export function summarizeBalances(rows) {
  let debit = 0;
  let credit = 0;
  let owe = 0;
  for (const r of rows || []) {
    debit += r.debit;
    credit += r.credit;
    if (r.balance > 0) owe += r.balance;
  }
  return { count: (rows || []).length, debit: r2(debit), credit: r2(credit), owe: r2(owe), balance: r2(debit - credit) };
}

/* ───────── 对账明细（某个往来的已过账单据流水） ───────── */

export function statementParams(kind) {
  const K = reconKind(kind);
  return { type: [...K.debitTypes, ...K.creditTypes].join(','), status: 'confirmed', limit: 2000 };
}

/**
 * 把往来的已过账单据排成流水：借方单据 +金额、贷方单据 −金额，逐笔累计余额（最后一行 = 总表上的余额）。
 * 后端按名称模糊匹配（LIKE），这里按名称精确过滤，免得「宏达」把「宏达二厂」也带进来。
 */
export function buildStatement(docs, kind, partnerName) {
  const K = reconKind(kind);
  const name = str(partnerName).trim();
  const list = objList(docs)
    .filter((d) => str(d.partner_name).trim() === name)
    .sort((a, b) => str(a.doc_date).slice(0, 10).localeCompare(str(b.doc_date).slice(0, 10)) || num(a.id) - num(b.id));
  let bal = 0;
  const rows = list.map((d) => {
    const type = str(d.doc_type);
    const debit = K.debitTypes.includes(type);
    const total = num(d.total_amt);
    const delta = debit ? total : -total;
    bal = r2(bal + delta);
    return {
      key: `${d.id}`,
      id: d.id,
      docNo: str(d.doc_no),
      docDate: str(d.doc_date).slice(0, 10),
      typeLabel: DOC_ZH[type] || str(d.type_label) || type,
      stateLabel: str(d.gjp_state).trim(),
      debit: debit ? total : 0,
      credit: debit ? 0 : total,
      balance: bal,
      remark: str(d.remark).replace(/\n?\[改单 by[^\]]*\]/g, '').trim(),
    };
  });
  return { rows, balance: bal };
}

/* ───────── 超期应收应付 ───────── */

export const OVERDUE_SIDE_OPTIONS = [
  { value: 'customer', label: '应收（客户）' },
  { value: 'supplier', label: '应付（供应商）' },
];
export const OVERDUE_VIEW_OPTIONS = [{ value: 'bill', label: '按单据' }];
/** 默认账龄 ≥30 天（「全部」即默认）；可再选 60 / 90 / 180 */
export const OVERDUE_DAYS_OPTIONS = [
  { value: '60', label: '≥60天' },
  { value: '90', label: '≥90天' },
  { value: '180', label: '≥180天' },
];
export const DEFAULT_OVERDUE_DAYS = 30;
export const overdueDays = (v) => Math.max(1, Math.floor(num(v)) || DEFAULT_OVERDUE_DAYS);

const sideLabel = (kind) => (kind === 'supplier' ? '应付' : '应收');

export function normalizeAgingRow(raw, kind) {
  const r = asObj(raw);
  return {
    key: `${kind}|${str(r.name)}`,
    side: sideLabel(kind),
    kind,
    name: str(r.name).trim(),
    contact: str(r.contact),
    phone: str(r.phone),
    balance: num(r.balance),
    lastDate: str(r.last_bill_date).slice(0, 10),
    age: Math.floor(num(r.age_days)),
    bucket: str(r.bucket),
    overdue: !!r.overdue,
  };
}

export function normalizeOverdueBill(raw, kind) {
  const r = asObj(raw);
  return {
    key: `${kind}|${str(r.doc_no)}`,
    side: sideLabel(kind),
    kind,
    typeLabel: str(r.doc_type_name) || DOC_ZH[str(r.doc_type)] || str(r.doc_type),
    docNo: str(r.doc_no),
    name: str(r.partner_name).trim(),
    docDate: str(r.doc_date).slice(0, 10),
    totalAmt: num(r.total_amt),
    dueDate: str(r.due_date).slice(0, 10),
    unsettled: num(r.unsettled_amt),
    createdBy: str(r.created_by),
    age: Math.floor(num(r.age_days)),
  };
}

/** 同时查应收 + 应付时把两份结果并成一张表：先按账龄降序，再按往来名 */
export function mergeOverdue(lists) {
  return (lists || []).flat().sort((a, b) => b.age - a.age || a.name.localeCompare(b.name, 'zh-CN'));
}

export function summarizeOverdue(rows) {
  let recv = 0;
  let pay = 0;
  for (const r of rows || []) {
    const v = r.unsettled != null ? r.unsettled : Math.max(0, r.balance);
    if (r.kind === 'supplier') pay += v;
    else recv += v;
  }
  return { count: (rows || []).length, recv: r2(recv), pay: r2(pay) };
}
