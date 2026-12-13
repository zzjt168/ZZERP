// 往来单位（客户 / 供应商）：后端字段 <-> 前端字段的纯函数适配层（无依赖，可 node --test）。
// 后端：zezong/erp_api.py `/api/erp/partners`（partners 表），应收余额来自 `/api/erp/partner-balances`。
import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

export const CUSTOMER_WRITE_PERM = 'erp.customers.write';

/** 客户页 / 供应商页共用一套页面，差异收在这里 */
export const PARTNER_PAGES = {
  customer: {
    kind: 'customer',
    label: '客户',
    writePerm: CUSTOMER_WRITE_PERM,
    deny: '无客户建档权限',
    listPath: '/customers',
    tableKey: 'customers',
    balanceLabel: '应收余额',
    oweLabel: '应收',
    oweTotal: '应收欠款合计',
    docKind: 'so',
    kindOptions: [
      { value: 'customer', label: '客户' },
      { value: 'both', label: '客商（兼供应商）' },
    ],
    filterKinds: [
      { value: 'customer', label: '客户' },
      { value: 'both', label: '客商' },
    ],
  },
  supplier: {
    kind: 'supplier',
    label: '供应商',
    writePerm: 'erp.suppliers.write',
    deny: '无供应商建档权限',
    listPath: '/suppliers',
    tableKey: 'suppliers',
    balanceLabel: '应付余额',
    oweLabel: '应付',
    oweTotal: '应付欠款合计',
    docKind: 'po',
    kindOptions: [
      { value: 'supplier', label: '供应商' },
      { value: 'both', label: '客商（兼客户）' },
    ],
    filterKinds: [
      { value: 'supplier', label: '供应商' },
      { value: 'both', label: '客商' },
    ],
  },
};
export const partnerPage = (k) => PARTNER_PAGES[k] || PARTNER_PAGES.customer;

/** 往来档案里没有分类的统一叫「未分类」（后端 partners.category 默认值） */
export const UNCATEGORIZED = '未分类';
export const KIND_LABEL = { customer: '客户', supplier: '供应商', both: '客商' };
/** 客户页新增 / 编辑可选的类型（客商 = 既是客户又是供应商） */
export const CUSTOMER_KIND_OPTIONS = [
  { value: 'customer', label: '客户' },
  { value: 'both', label: '客商（兼供应商）' },
];

export function normalizePartnerRow(raw) {
  const r = asObj(raw);
  const kind = ['customer', 'supplier', 'both'].includes(r.kind) ? r.kind : 'customer';
  return {
    id: r.id == null ? null : r.id,
    name: str(r.name).trim(),
    kind,
    kindLabel: KIND_LABEL[kind],
    contact: str(r.contact),
    phone: str(r.phone),
    note: str(r.note),
    category: str(r.category).trim() || UNCATEGORIZED,
    createdAt: str(r.created_at).slice(0, 10),
    balance: 0,
  };
}

export const isCustomer = (p) => p.kind === 'customer' || p.kind === 'both';
/** 客户页（kind=customer）/ 供应商页（kind=supplier）各自包含的行：本类 + 客商 */
export const isPartnerOf = (p, kind) => p.kind === kind || p.kind === 'both';

/** 把 partner-balances（按客户汇总的应收）按名称并进客户行；没有往来的客户余额为 0 */
export function withBalances(rows, balanceRows) {
  const map = new Map();
  for (const b of objList(balanceRows)) map.set(str(b.name).trim(), num(b.balance));
  return (rows || []).map((p) => ({ ...p, balance: map.has(p.name) ? map.get(p.name) : 0 }));
}

export function summarizePartners(rows) {
  let owe = 0;
  for (const r of rows || []) if (r.balance > 0) owe += r.balance;
  return { count: (rows || []).length, owe: Math.round(owe * 100) / 100 };
}

export const OWE_OPTIONS = [{ value: 'owe', label: '有欠款' }];

/** 客户 / 供应商页筛选：kind（本类 / 客商）、owe（有欠款）、category（分类名，窄屏「分类」筛选；空 = 全部） */
export function filterPartners(rows, { kind = '', owe = '', category = '' } = {}) {
  return (rows || []).filter(
    (p) => (!kind || p.kind === kind) && (owe !== 'owe' || p.balance > 0.005) && (!category || p.category === category),
  );
}

/** 往来里出现过的分类名（去重，「未分类」放最后），供窄屏「分类」选择 */
export function categoriesOf(rows) {
  const set = new Set();
  for (const p of rows || []) set.add(p.category || UNCATEGORIZED);
  return [...set].sort((a, b) => (a === UNCATEGORIZED) - (b === UNCATEGORIZED) || a.localeCompare(b, 'zh-CN'));
}

/** 窄屏汇总条：共 N 个 / 有欠款 N 个 / 欠款合计（只数余额 > 0 的） */
export function summarizeOwe(rows) {
  let owing = 0;
  let owe = 0;
  for (const r of rows || []) {
    if (r.balance > 0.005) {
      owing += 1;
      owe += r.balance;
    }
  }
  return { count: (rows || []).length, owing, owe: Math.round(owe * 100) / 100 };
}

export function blankPartner(kind = 'customer') {
  return { id: 0, name: '', kind, contact: '', phone: '', note: '' };
}

/** 同名（忽略大小写 / 首尾空格）的已有往来；selfId 是正在编辑的那条 */
export function findSameName(all, name, selfId = 0) {
  const n = str(name).trim().toLowerCase();
  if (!n) return null;
  return (all || []).find((p) => p.name.toLowerCase() === n && Number(p.id) !== Number(selfId)) || null;
}

/**
 * 保存前校验。后端新建同名会「合并覆盖」已有档案（upsert），所以新建 / 改名时前端必须先挡同名，
 * 尤其是已被登记成供应商的名字（直接保存会把它改成客户）。
 */
export function validatePartner(form, all, label = '客户') {
  const errors = { name: '', phone: '' };
  const name = str(form.name).trim();
  if (!name) errors.name = `请填写${label}名称`;
  else {
    const dup = findSameName(all, name, form.id);
    if (dup) {
      errors.name =
        dup.kind === 'supplier'
          ? `「${name}」已是供应商，不能再新建同名${label}（可到供应商里改为客商）`
          : `已有同名${label}「${dup.name}」，请直接编辑它`;
    }
  }
  const phone = str(form.phone).trim();
  if (phone && !/^[0-9+\-()\s#,;、/]{3,40}$/.test(phone)) errors.phone = '电话只能含数字、+ - ( ) 空格';
  const messages = Object.values(errors).filter(Boolean);
  return { ok: messages.length === 0, errors, messages };
}

export function toPartnerPayload(form) {
  const out = {
    name: str(form.name).trim(),
    kind: ['customer', 'supplier', 'both'].includes(form.kind) ? form.kind : 'customer',
    contact: str(form.contact).trim(),
    phone: str(form.phone).trim(),
    note: str(form.note).trim(),
  };
  if (form.id) out.id = form.id;
  return out;
}
