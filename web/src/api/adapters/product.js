// 后端字段 -> 前端字段的纯函数适配层（无依赖，可 node --test）。
// 后端：zezong/goods_store.py（products / product_categories），经 /api/erp/products*。

const num = (v) => {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
};

export const READONLY_REASON = '来自管家婆，只读';

/** gjp_id 有值 = 由管家婆同步而来；无值 = 泽众自有建档 */
export function normalizeProduct(r) {
  const gjpId = r.gjp_id ? Number(r.gjp_id) : null;
  return {
    id: r.id,
    code: r.sku || '',
    name: r.name || '',
    category: r.category || '',
    categoryId: r.category_id == null ? null : Number(r.category_id),
    unit: r.unit || '',
    costPrice: num(r.cost),
    salePrice: num(r.price),
    tradePrice: num(r.trade_price),
    stock: num(r.stock_qty),
    barcode: r.barcode || '',
    memCode: r.mem_code || '',
    brand: r.brand || '',
    spec: r.spec || '',
    model: r.model || '',
    supplier: r.supplier || '',
    note: r.note || '',
    goodsType: r.goods_type || '普通商品',
    disabled: !!Number(r.is_stop || 0),
    useMultiUnit: !!Number(r.use_multi_unit || 0),
    source: gjpId ? 'gjp' : 'own',
    gjpId,
    units: (r.units || []).map((u) => ({
      name: u.unit_name,
      rate: num(u.rate || 1),
      isBase: !!Number(u.is_base || 0),
    })),
    prices: (r.prices || []).map((p) => ({
      unit: p.unit_name,
      name: p.price_name,
      value: num(p.price_value),
    })),
    warehouseStocks: (r.stocks || []).map((s) => ({
      warehouse: s.warehouse,
      qty: num(s.qty != null ? s.qty : s.stock_qty),
    })),
    createdAt: r.created_at || '',
    updatedAt: r.updated_at || '',
  };
}

/** 是否可编辑：只有泽众自有商品（无 gjp_id）且账号有建档权限 */
export function editState(product, canWrite) {
  if (product.source === 'gjp') return { editable: false, reason: READONLY_REASON };
  if (!canWrite) return { editable: false, reason: '无商品建档权限' };
  return { editable: true, reason: '' };
}

/** 前端表单 -> save_product 入参。保留 id 以走 UPDATE，并回传 use_multi_unit 以免被重置；不带 units/prices 数组，后端不会动子表 */
export function toBackendProduct(form) {
  const out = {
    sku: String(form.code || '').trim(),
    name: String(form.name || '').trim(),
    unit: String(form.unit || '').trim() || 'PCS',
    category: form.category || '',
    cost: num(form.costPrice),
    price: num(form.salePrice),
    trade_price: num(form.tradePrice),
    barcode: form.barcode || '',
    mem_code: form.memCode || '',
    brand: form.brand || '',
    spec: form.spec || '',
    model: form.model || '',
    supplier: form.supplier || '',
    note: form.note || '',
    goods_type: form.goodsType || '普通商品',
    is_stop: form.disabled ? 1 : 0,
    use_multi_unit: form.useMultiUnit ? 1 : 0,
  };
  if (form.id) out.id = form.id;
  if (form.forceDupName) out.force_dup_name = true;
  if (form.forceDupBarcode) out.force_dup_barcode = true;
  return out;
}

/**
 * list_categories（扁平，含 parent_id）-> el-tree 数据。
 * 根 id=0 是「未分类」，它的 parent_id 也是 0，需单独处理。
 */
export function buildCategoryTree(rows) {
  const nodes = new Map();
  for (const r of rows || []) {
    nodes.set(Number(r.id), {
      id: Number(r.id),
      label: r.name,
      namePath: r.name_path || r.name,
      parentId: Number(r.parent_id || 0),
      sort: Number(r.sort_order || 0),
      children: [],
    });
  }
  const roots = [];
  for (const n of nodes.values()) {
    const parent = n.id !== 0 && n.parentId !== 0 ? nodes.get(n.parentId) : null;
    (parent ? parent.children : roots).push(n);
  }
  const sortRec = (list) => {
    list.sort((a, b) => a.sort - b.sort || a.id - b.id);
    list.forEach((n) => sortRec(n.children));
  };
  sortRec(roots);
  // 「未分类」固定放最后
  roots.sort((a, b) => (a.id === 0) - (b.id === 0));
  return roots;
}

/** 点击树节点 -> 列表查询参数。未分类(id=0)后端需走 category 名称；其余按 id 含子树 */
export function categoryQuery(node) {
  if (!node || node.id === 'all') return {};
  if (node.id === 0) return { category: '未分类' };
  return { category_id: node.id };
}

export function listQuery({ q, node, page, pageSize }) {
  const params = { ...categoryQuery(node), limit: pageSize, offset: (page - 1) * pageSize };
  if (q && q.trim()) params.q = q.trim();
  return params;
}
