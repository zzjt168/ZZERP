// 后端字段 -> 前端字段的纯函数适配层（无依赖，可 node --test）。
// 后端：/api/erp/partners，字段：id, kind, name, contact, phone, note, category, created_at

import { asObj, toStr } from '../../utils/safe.js';

export const KIND_MAP = {
  customer: '客户',
  supplier: '供应商',
  both: '客户/供应商',
};

export function normalizePartner(raw) {
  const r = asObj(raw);
  const kind = toStr(r.kind || '').toLowerCase();
  return {
    id: r.id == null ? null : r.id,
    name: toStr(r.name),
    kind,
    kindLabel: KIND_MAP[kind] || '',
    category: toStr(r.category) || '未分类',
    contact: toStr(r.contact),
    phone: toStr(r.phone),
    note: toStr(r.note),
    createdAt: toStr(r.created_at),
  };
}

export function filterPartners(rows, q) {
  if (!q || !toStr(q).trim()) return rows || [];
  const kw = toStr(q).trim().toLowerCase();
  return (rows || []).filter((p) => {
    const n = toStr(p.name || '').toLowerCase();
    const c = toStr(p.contact || '').toLowerCase();
    const ph = toStr(p.phone || '').toLowerCase();
    const cat = toStr(p.category || '').toLowerCase();
    return n.includes(kw) || c.includes(kw) || ph.includes(kw) || cat.includes(kw);
  });
}

export function sortPartners(rows) {
  const arr = rows || [];
  return [...arr].sort((a, b) => {
    const an = toStr(a.name || '');
    const bn = toStr(b.name || '');
    return an.localeCompare(bn, 'zh-CN');
  });
}

export { pageSlice } from './product.js';
