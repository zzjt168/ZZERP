import http from './http';
import { historyParams, normalizeHistory } from './adapters/stockHistory';

/** 某商品的出入库流水（只读，已过账单据） */
export async function fetchStockHistory(query) {
  const j = await http.get('/api/erp/sku-stock-history', { params: historyParams(query) });
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return normalizeHistory(j);
}
