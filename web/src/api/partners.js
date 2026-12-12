import http from './http';
import { asArray } from '@/utils/safe';
import { isPartnerOf, normalizePartnerRow, toPartnerPayload, withBalances } from './adapters/partner';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.needConfirm = j && j.need_confirm;
    throw e;
  }
  return j;
}

/**
 * 全部往来单位（客户 + 供应商）：新建 / 改名前要用它查同名，避免后端 upsert 把别人的档案冲掉。
 * 应收 / 应付余额取不到（无财务查看权限等）不影响列表，余额按 0 显示。
 */
export async function fetchPartnerBook() {
  const j = unwrap(await http.get('/api/erp/partners'));
  return asArray(j.rows).map(normalizePartnerRow).filter((p) => p.name);
}

export async function fetchBalances(kind) {
  try {
    const j = unwrap(await http.get('/api/erp/partner-balances', { params: { kind }, silent: true }));
    return asArray(j.rows);
  } catch (_) {
    return [];
  }
}

/** 客户 / 供应商页数据（kind=customer|supplier）：{ book: 全部往来, rows: 本类往来（含应收 / 应付余额） } */
export async function fetchPartners(kind) {
  const [book, bal] = await Promise.all([fetchPartnerBook(), fetchBalances(kind)]);
  return { book, rows: withBalances(book.filter((p) => isPartnerOf(p, kind)), bal) };
}

/** 新增 / 改档（有 id 按 id 改，不串档） */
export async function savePartner(form) {
  const j = unwrap(await http.post('/api/erp/partners', toPartnerPayload(form)));
  return normalizePartnerRow(j.partner || { id: j.id, ...toPartnerPayload(form) });
}
