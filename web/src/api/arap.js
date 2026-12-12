import http from './http';
import { asArray } from '@/utils/safe';
import {
  mergeOverdue,
  normalizeAgingRow,
  normalizeBalanceRow,
  normalizeOverdueBill,
  overdueDays,
  statementParams,
} from './adapters/arap';

function unwrap(j) {
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return j;
}

/** 往来余额总表（已过账口径）；有「借方 / 贷方 / 余额」，无往来的客户不会出现 */
export async function fetchBalanceRows(kind) {
  const j = unwrap(await http.get('/api/erp/partner-balances', { params: { kind } }));
  return asArray(j.rows).map(normalizeBalanceRow).filter((r) => r.name);
}

/** 某往来的已过账单据（对账明细原料）；后端按名称模糊匹配，精确过滤在 adapters/arap.buildStatement */
export async function fetchStatementDocs(kind, partnerName) {
  const j = unwrap(await http.get('/api/erp/docs', { params: { ...statementParams(kind), partner: partnerName } }));
  return asArray(j.rows);
}

/** 超期按往来：只留 overdue=true 的行 */
async function fetchAging(kind, days) {
  const j = unwrap(await http.get('/api/erp/partner-aging', { params: { kind, days } }));
  return asArray(j.rows).map((r) => normalizeAgingRow(r, kind)).filter((r) => r.overdue);
}

async function fetchBills(kind, days) {
  const j = unwrap(await http.get('/api/erp/overdue-bills', { params: { kind, days, limit: 2000 } }));
  return asArray(j.rows).map((r) => normalizeOverdueBill(r, kind));
}

/** kinds：['customer'] / ['supplier'] / 两者；view：'' 按往来 / 'bill' 按单据 */
export async function fetchOverdue({ kinds, view, days }) {
  const d = overdueDays(days);
  const one = view === 'bill' ? fetchBills : fetchAging;
  return mergeOverdue(await Promise.all(kinds.map((k) => one(k, d))));
}
