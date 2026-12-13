import http from './http';
import { asArray } from '@/utils/safe';
import { memoAsync } from '@/utils/memoAsync';
import {
  DOC_TYPE,
  docKind,
  listParams,
  pageParams,
  normalizeOrderDetail,
  normalizeOrderRow,
  normalizePartner,
  normalizeProductHit,
  normalizeSalesperson,
  normalizeWarehouse,
  runConfirmFlow,
  stripTag,
  toSavePayload,
  withTag,
} from './adapters/saleOrder';

/** 后端业务错误是 HTTP 200 + {ok:false,error}；统一转成 Error（保留 need_confirm / code） */
function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.needConfirm = j && j.need_confirm;
    e.code = j && j.code;
    throw e;
  }
  return j;
}

export async function fetchOrders(filters) {
  const params = listParams(filters);
  const j = unwrap(await http.get('/api/erp/docs', { params }));
  const rows = asArray(j.rows).map(normalizeOrderRow);
  return { rows, truncated: rows.length >= params.limit };
}

/**
 * 服务端分页取一页：{ rows, total, sums }。后端不认 offset 的老版本会忽略它并返回无 total 的整批，
 * 此时 total 退化为本批行数（部署瞬间新前端遇到旧后端的兜底，不会白屏）。
 */
export async function fetchOrdersPage(filters, opts) {
  const params = pageParams(filters, opts);
  const j = unwrap(await http.get('/api/erp/docs', { params }));
  const rows = asArray(j.rows).map(normalizeOrderRow);
  const s = j.sums || {};
  return {
    rows,
    total: Number.isFinite(Number(j.total)) && j.total !== undefined ? Number(j.total) : rows.length,
    sums: { totalQty: Number(s.total_qty) || 0, totalAmt: Number(s.total_amt) || 0, paidAmt: Number(s.paid_amt) || 0 },
    paged: j.total !== undefined,
  };
}

export async function fetchOrder(id, kind = DOC_TYPE) {
  const K = docKind(kind);
  const j = unwrap(await http.get(`/api/erp/docs/${id}`));
  if (!j.doc || typeof j.doc !== 'object') throw new Error('单据不存在或已被删除');
  if (j.doc && j.doc.doc_type && j.doc.doc_type !== K.type) throw new Error(`该单据不是${K.title}`);
  if (K.tag && !String(j.doc.remark || '').includes(K.tag)) throw new Error(`该单据不是${K.title}`);
  const order = normalizeOrderDetail(j.doc);
  if (K.tag) order.remark = stripTag(order.remark, K.tag);
  return order;
}

/** 新增或改草稿；返回保存后的完整订单（表单形态） */
export async function saveOrder(form, kind = DOC_TYPE) {
  const K = docKind(kind);
  const { path, body } = toSavePayload(form, K.type);
  if (K.tag) body.note = withTag(body.note, K.tag);
  const j = unwrap(await http.post(path, body));
  const order = normalizeOrderDetail(j.doc);
  if (K.tag) order.remark = stripTag(order.remark, K.tag);
  return order;
}

/** 审核（后端叫过账 confirm）。askConfirm(tip, kind) 用于金额为 0 / 低于成本等二次确认 */
export async function confirmOrder(id, askConfirm) {
  const j = await runConfirmFlow((flags) => http.post('/api/erp/docs/confirm', { id, ...flags }), askConfirm);
  return normalizeOrderDetail(j.doc);
}

/** 弃审（后端 recall）：已过账且无转出单据 → 回草稿 */
export async function recallOrder(id) {
  const j = unwrap(await http.post('/api/erp/docs/recall', { id }));
  return normalizeOrderDetail(j.doc);
}

/**
 * 订单转单：销售订单→销售单 / 进货订单→进货单。后端会直接生成并过账正式单（动库存），订单状态变「部分调用 / 已完成」。
 * convertQtys：{ 货号或品名: 本次数量 }，超过剩余按剩余转。
 */
export async function convertOrder(id, convertQtys) {
  const j = unwrap(await http.post('/api/erp/docs/convert', { id, convert_qtys: convertQtys }));
  return { doc: j.doc, orderState: j.source_order_state || '' };
}

/** 红冲（正式单已过账后的更正）：生成一张数量金额取反的红字单，原单保留并标「已红冲」；订单不支持 */
export async function redStornoOrder(id) {
  return unwrap(await http.post('/api/erp/docs/red-storno', { id }));
}

/** 删除：后端「强制删除」，无转出销售单时可删草稿/已过账 */
export async function deleteOrder(id) {
  return unwrap(await http.post('/api/erp/docs/force-delete', { id }));
}

export async function searchPartners(q = '', partnerKind = 'customer') {
  const j = unwrap(await http.get('/api/erp/partners', { params: { kind: partnerKind, q }, silentLoading: true }));
  return asArray(j.rows).slice(0, 50).map(normalizePartner);
}

// 仓库名单几乎不变，每开一个列表 / 开单页签都重取一次（后端要汇总全库存，约 40ms）；30 秒内复用，改仓库档案后 reset
export const fetchWarehouses = memoAsync(async () => {
  const j = unwrap(await http.get('/api/erp/warehouses'));
  return asArray(j.rows).map(normalizeWarehouse);
}, 30000);
export const resetWarehouseCache = () => fetchWarehouses.reset();

/** 业务员档案需 erp.operators 权限，普通销售会被拒 —— 此时返回空，页面回落为「当前用户 + 可手填」 */
export async function fetchSalespeople() {
  try {
    const j = unwrap(await http.get('/api/erp/salespeople', { silent: true, silentLoading: true }));
    return asArray(j.rows || j.list).map(normalizeSalesperson).filter((s) => s.name);
  } catch (_) {
    return [];
  }
}

export async function searchProducts(q = '', limit = 20) {
  const j = unwrap(await http.get('/api/erp/products', { params: { q, limit, offset: 0 }, silentLoading: true }));
  return asArray(j.rows).map(normalizeProductHit);
}

/** 该往来最近一笔已过账销售 / 进货单价；失败/未启用都当没有 */
export async function fetchLastPrice(partner, sku, side = 'sell') {
  try {
    return unwrap(await http.get('/api/erp/last-price', { params: { side, sku, partner }, silent: true, silentLoading: true }));
  } catch (_) {
    return null;
  }
}
