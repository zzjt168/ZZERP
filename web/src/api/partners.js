import http from './http';
import { asArray } from '@/utils/safe';
import { normalizePartner, filterPartners, sortPartners } from './adapters/partner';

function assertOk(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.needConfirm = j && j.need_confirm;
    throw e;
  }
  return j;
}

export async function fetchCustomers({ q }) {
  const j = assertOk(await http.get('/api/erp/partners', { params: { kind: 'customer' } }));
  const rawRows = asArray(j.rows);
  const rows = rawRows.map(normalizePartner);
  const filtered = filterPartners(rows, q);
  const sorted = sortPartners(filtered);
  return { rows: sorted, total: sorted.length };
}
