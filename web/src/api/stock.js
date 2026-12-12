import http from './http';
import { asArray } from '@/utils/safe';
import { normalizeStockRow } from './adapters/stock';

/** 库存明细（商品 × 仓库，仅非零库存或有订单占用的行）。后端无分页 / 排序参数，筛选排序在前端做 */
export async function fetchStock() {
  const j = await http.get('/api/erp/inventory');
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return asArray(j.rows).map(normalizeStockRow);
}
