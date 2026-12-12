// 历史库存查询（某个商品的出入库流水）：纯函数适配层（无依赖，可 node --test）。
// 后端：`GET /api/erp/sku-stock-history?sku=&warehouse=&start_date=&end_date=&limit=`（zezong/erp_store.py sku_stock_history）：
// 只含已过账、会动库存的单据；返回期初 / 入库 / 出库 / 期末汇总 + 逐笔流水（带变动前 / 后库存）。
import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

export const HISTORY_LIMIT = 2000;

/** 查询入参 → 接口 query；range = ['YYYY-MM-DD','YYYY-MM-DD']（可空），warehouse 空 = 全部仓库 */
export function historyParams({ sku, warehouse, range } = {}) {
  const p = { sku: str(sku).trim(), limit: HISTORY_LIMIT };
  if (str(warehouse).trim()) p.warehouse = str(warehouse).trim();
  if (Array.isArray(range) && range[0]) p.start_date = range[0];
  if (Array.isArray(range) && range[1]) p.end_date = range[1];
  return p;
}

export function normalizeHistoryRow(raw, i = 0) {
  const r = asObj(raw);
  return {
    id: `h${i}`,
    date: str(r.date).slice(0, 10),
    bizType: str(r.biz_type),
    docName: str(r.doc_name),
    docNo: str(r.doc_no),
    warehouse: str(r.warehouse),
    partner: str(r.partner),
    qtyBefore: num(r.qty_before),
    qtyIn: num(r.qty_in),
    qtyOut: num(r.qty_out),
    qtyAfter: num(r.qty_after),
    confirmedBy: str(r.confirmed_by),
    remark: str(r.remark),
  };
}

/** 接口响应 → { sku, name, unit, warehouse, summary: { opening, totalIn, totalOut, closing }, rows } */
export function normalizeHistory(j) {
  const d = asObj(j);
  const s = asObj(d.summary);
  return {
    sku: str(d.sku),
    name: str(d.name),
    unit: str(d.unit),
    warehouse: str(d.warehouse),
    summary: { opening: num(s.opening_qty), totalIn: num(s.total_in), totalOut: num(s.total_out), closing: num(s.closing_qty) },
    rows: objList(d.rows).map(normalizeHistoryRow),
  };
}

/**
 * 输入框里的内容 → 要查哪个商品：编号 / 条码 / 助记码完全相等优先；否则只有一个候选就取它；
 * 多个候选返回 null（让用户自己点选），没有候选也返回 null。candidates = searchProducts 的结果。
 */
export function pickHistorySku(candidates, text) {
  const q = str(text).trim().toLowerCase();
  const list = candidates || [];
  if (!q || !list.length) return null;
  const exact = list.find((p) => [p.sku, p.barcode, p.memCode].some((x) => x && String(x).toLowerCase() === q));
  if (exact) return exact;
  return list.length === 1 ? list[0] : null;
}

export const isHistoryTruncated = (rows) => (rows || []).length >= HISTORY_LIMIT;

export const STOCK_HISTORY_PAGE = { menuId: 'stock_history', listPath: '/stock/history', routeName: 'StockHistory', title: '历史库存查询', tableKey: 'stock_history' };
