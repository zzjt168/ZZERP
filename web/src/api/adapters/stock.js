// 库存查询：后端字段 -> 前端字段的纯函数适配层（无依赖，可 node --test）。
// 后端：`/api/erp/inventory`（zezong/erp_store.py inventory_rows）：按「商品 × 仓库」展开；
// 实际库存 = 已过账出入库账面；订单占用 = 已过账销售订单未发量；可用 = 实际 − 占用。
import { asObj, toNum as num, toStr as str } from '../../utils/safe.js';
import { matchKeyword } from '../../utils/tableSort.js';

const r2 = (n) => Math.round(n * 100) / 100;
const r4 = (n) => Math.round(n * 10000) / 10000;

export function normalizeStockRow(raw) {
  const r = asObj(raw);
  const qty = num(r.stock_qty != null ? r.stock_qty : r.qty);
  const cost = num(r.avg_cost) > 0 ? num(r.avg_cost) : num(r.cost);
  const reserved = num(r.reserved_qty);
  return {
    key: `${r.product_id == null ? str(r.sku) : r.product_id}|${str(r.warehouse) || '默认仓'}`,
    productId: r.product_id == null ? null : r.product_id,
    sku: str(r.sku),
    name: str(r.name),
    unit: str(r.unit),
    warehouse: str(r.warehouse) || '默认仓',
    qty,
    reserved,
    available: r.available_qty != null ? num(r.available_qty) : qty - reserved,
    cost,
    price: num(r.price),
    value: r2(qty * cost),
  };
}

export const STOCK_STATE_OPTIONS = [
  { value: 'neg', label: '负库存' },
  { value: 'reserved', label: '有订单占用' },
  { value: 'short', label: '可用不足' },
];

const STATE_TEST = {
  neg: (r) => r.qty < -0.0001,
  reserved: (r) => r.reserved > 0.0001,
  short: (r) => r.available < -0.0001,
};

/** 关键字（编号 / 名称 / 仓库）+ 状态标签 + 仓库多选，都在前端过滤（后端只给全量） */
export function filterStock(rows, { q = '', state = '', warehouses = [] } = {}) {
  const test = STATE_TEST[state];
  const whs = new Set(warehouses || []);
  return (rows || []).filter(
    (r) => matchKeyword(r, q, ['sku', 'name', 'warehouse']) && (!test || test(r)) && (!whs.size || whs.has(r.warehouse)),
  );
}

export function summarizeStock(rows) {
  let qty = 0;
  let reserved = 0;
  let value = 0;
  const skus = new Set();
  for (const r of rows || []) {
    qty += r.qty;
    reserved += r.reserved;
    value += r.value;
    skus.add(r.sku);
  }
  return { count: (rows || []).length, skus: skus.size, qty: r4(qty), reserved: r4(reserved), value: r2(value) };
}
