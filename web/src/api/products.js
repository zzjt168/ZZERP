import http from './http';
import { asArray, toNum } from '@/utils/safe';
import { buildCategoryTree, listQuery, normalizeProduct, toBackendProduct } from './adapters/product';

function assertOk(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.needConfirm = j && j.need_confirm;
    throw e;
  }
  return j;
}

export async function fetchCategoryTree() {
  const j = assertOk(await http.get('/api/erp/product-categories'));
  return buildCategoryTree(j.rows);
}

export async function fetchProducts({ q, node, page, pageSize }) {
  const j = assertOk(await http.get('/api/erp/products', { params: listQuery({ q, node, page, pageSize }) }));
  return { rows: asArray(j.rows).map(normalizeProduct), total: toNum(j.total), stockSum: toNum(j.stock_sum) };
}

export async function fetchProduct(id) {
  const j = assertOk(await http.get(`/api/erp/products/${id}`));
  if (!j.product || typeof j.product !== 'object') throw new Error('商品不存在或已被删除');
  return normalizeProduct(j.product);
}

/** 新增/编辑自有商品。管家婆商品不应走到这里（UI 已置灰；后端本身也不会写回管家婆） */
export async function saveProduct(form) {
  const j = assertOk(await http.post('/api/erp/products', toBackendProduct(form)));
  return normalizeProduct(j.product);
}

export async function deleteProduct(id) {
  return assertOk(await http.post('/api/erp/products/delete', { id }));
}

/** 导出用：按当前过滤条件分批取全量 */
export async function fetchAllProducts({ q, node }, max = 10000) {
  const size = 1000;
  const out = [];
  let total = 0;
  for (let page = 1; out.length < max; page++) {
    const r = await fetchProducts({ q, node, page, pageSize: size });
    total = r.total;
    out.push(...r.rows);
    if (out.length >= total || !r.rows.length) break;
  }
  return out;
}
