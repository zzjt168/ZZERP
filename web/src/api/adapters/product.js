// 后端字段 -> 前端字段的纯函数适配层（无依赖，可 node --test）。
// 后端：zezong/goods_store.py（products / product_categories），经 /api/erp/products*。

import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

export const READONLY_REASON = '同步档案，只读';

/** gjp_id 有值 = 外部同步而来的档案（只读）；无值 = 泽众自建。字段名保留，界面不显示外部系统品牌 */
export function normalizeProduct(raw) {
  const r = asObj(raw);
  const gjpNum = Number(r.gjp_id);
  const gjpId = r.gjp_id && Number.isFinite(gjpNum) && gjpNum > 0 ? gjpNum : null;
  const catId = r.category_id == null || r.category_id === '' ? null : Number(r.category_id);
  return {
    id: r.id == null ? null : r.id,
    code: str(r.sku),
    name: str(r.name),
    category: str(r.category),
    categoryId: Number.isFinite(catId) ? catId : null,
    unit: str(r.unit),
    costPrice: num(r.cost),
    salePrice: num(r.price),
    tradePrice: num(r.trade_price),
    stock: num(r.stock_qty),
    barcode: str(r.barcode),
    memCode: str(r.mem_code),
    brand: str(r.brand),
    spec: str(r.spec),
    model: str(r.model),
    supplier: str(r.supplier),
    note: str(r.note),
    goodsType: str(r.goods_type) || '普通商品',
    disabled: !!num(r.is_stop),
    useMultiUnit: !!num(r.use_multi_unit),
    source: gjpId ? 'gjp' : 'own',
    gjpId,
    units: objList(r.units).map((u) => ({
      name: str(u.unit_name),
      rate: num(u.rate) || 1,
      isBase: !!num(u.is_base),
    })),
    prices: objList(r.prices).map((p) => ({
      unit: str(p.unit_name),
      name: str(p.price_name),
      value: num(p.price_value),
    })),
    warehouseStocks: objList(r.stocks).map((s) => ({
      warehouse: str(s.warehouse),
      qty: num(s.qty != null ? s.qty : s.stock_qty),
    })),
    createdAt: str(r.created_at),
    updatedAt: str(r.updated_at),
  };
}

/** 是否可编辑：只有泽众自有商品（无 gjp_id）且账号有建档权限 */
export function editState(product, canWrite) {
  if (product && product.source === 'gjp') return { editable: false, reason: READONLY_REASON };
  if (!canWrite) return { editable: false, reason: '无商品建档权限' };
  return { editable: true, reason: '' };
}

/** 前端表单 -> save_product 入参。保留 id 以走 UPDATE，并回传 use_multi_unit 以免被重置；不带 units/prices 数组，后端不会动子表 */
export function toBackendProduct(raw) {
  const form = asObj(raw);
  const out = {
    sku: str(form.code).trim(),
    name: str(form.name).trim(),
    unit: str(form.unit).trim() || 'PCS',
    category: str(form.category),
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
  for (const r of objList(rows)) {
    const id = Number(r.id);
    if (!Number.isFinite(id) || nodes.has(id)) continue;
    nodes.set(id, {
      id,
      label: str(r.name),
      namePath: str(r.name_path) || str(r.name),
      parentId: num(r.parent_id),
      sort: num(r.sort_order),
      children: [],
    });
  }
  // 沿 parent 链走一遍：自指或成环的节点视作根，避免脏数据造成递归爆栈 / 节点丢失
  const reachesRoot = (n) => {
    const seen = new Set([n.id]);
    let cur = n;
    while (cur.id !== 0 && cur.parentId !== 0) {
      const p = nodes.get(cur.parentId);
      if (!p) return true;
      if (seen.has(p.id)) return false;
      seen.add(p.id);
      cur = p;
    }
    return true;
  };
  const roots = [];
  for (const n of nodes.values()) {
    const parent = n.id !== 0 && n.parentId !== 0 && n.parentId !== n.id && reachesRoot(n) ? nodes.get(n.parentId) : null;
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

/** 在分类树里按 id 找节点（id 可为数字或其字符串形式）；找不到返回 null */
export function findCategory(tree, id) {
  if (id == null || id === '') return null;
  const want = String(id);
  for (const n of tree || []) {
    if (String(n.id) === want) return n;
    const hit = findCategory(n.children, id);
    if (hit) return hit;
  }
  return null;
}

/** 点击树节点 -> 列表查询参数。未分类(id=0)后端需走 category 名称；其余按 id 含子树 */
export function categoryQuery(node) {
  if (!node || node.id == null || node.id === 'all') return {};
  if (node.id === 0) return { category: '未分类' };
  return { category_id: node.id };
}

export function listQuery({ q, node, page, pageSize, warehouse, order, includeStopped } = {}) {
  const size = Math.max(1, Math.floor(num(pageSize)) || 20);
  const p = Math.max(1, Math.floor(num(page)) || 1);
  const params = { ...categoryQuery(node), limit: size, offset: (p - 1) * size };
  const kw = str(q).trim();
  if (kw) params.q = kw;
  if (str(warehouse).trim()) params.warehouse = str(warehouse).trim();
  if (order) params.order = str(order);
  if (includeStopped) params.only_enabled = '0';
  return params;
}

/**
 * 分类多选：后端 /api/erp/products 只认单个 category_id（含子树）。
 * 前端对每个勾选的分类各取全量，再按商品 id 求并集（父子同时勾选 / 子树重叠会重复，靠 id 去重，保留首次出现顺序）。
 */
export function unionProducts(lists) {
  const seen = new Set();
  const out = [];
  for (const list of lists || []) {
    for (const p of list || []) {
      const key = p && p.id != null ? p.id : null;
      if (key == null) {
        out.push(p);
        continue;
      }
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(p);
    }
  }
  return out;
}

/** 本地分页（并集结果用） */
export function pageSlice(rows, page, pageSize) {
  const size = Math.max(1, Math.floor(num(pageSize)) || 20);
  const p = Math.max(1, Math.floor(num(page)) || 1);
  return (rows || []).slice((p - 1) * size, p * size);
}

/** 库存排序方向（窄屏「库存数量」排序钮）：'' → 默认按编号；desc / asc → 后端 order 参数 */
export const STOCK_ORDERS = { desc: 'stock_desc', asc: 'stock_asc' };

/**
 * 库存数量的「含箱盘」说明：按多单位换算率从大到小取整拆分，如 3523000 个 → 「90箱,1盘」。
 * 只列换算率 > 1 的非基本单位；没有多单位 / 不足一个大单位返回 ''（基本单位数量照常显示）。
 */
export function stockBreakdown(stock, units) {
  let rest = Math.floor(Math.abs(num(stock)) + 1e-9);
  const big = objList(units)
    .map((u) => ({ name: str(u.name), rate: num(u.rate) }))
    .filter((u) => u.name && u.rate > 1)
    .sort((a, b) => b.rate - a.rate);
  const parts = [];
  for (const u of big) {
    const n = Math.floor(rest / u.rate + 1e-9);
    if (n > 0) {
      parts.push(`${n}${u.name}`);
      rest -= n * u.rate;
    }
  }
  return parts.join(',');
}

/** 商品列表窄屏行上的「库存数量」一行：3523000PCS (个)(90箱,1盘) */
export function stockText(p) {
  const n = num(p && p.stock);
  const base = `${Number(n.toFixed(4)).toLocaleString('zh-CN', { maximumFractionDigits: 4 })}${str(p && p.unit)}`;
  const bd = stockBreakdown(n, p && p.units);
  return bd ? `${base}(${bd})` : base;
}

/** 本地按库存排序（分类多选走前端并集时用）；order: 'desc' | 'asc' | '' */
export function sortByStock(rows, order) {
  if (!order) return rows || [];
  const k = order === 'asc' ? 1 : -1;
  return [...(rows || [])].sort((a, b) => k * (num(a.stock) - num(b.stock)));
}

/** 库存金额 = 库存 × 采购价（并集 / 本地汇总用，与后端 stock_value 同口径） */
export function stockValueOf(rows) {
  return Math.round((rows || []).reduce((a, p) => a + num(p.stock) * num(p.costPrice), 0) * 100) / 100;
}

/** 商品单价：管家婆式「¥ 0 / ¥ 1.2」——最多 4 位小数、去掉末尾 0、不加千分位 */
export function priceText(n) {
  return `¥ ${Number(num(n).toFixed(4))}`;
}
