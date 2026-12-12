// 客户分类 / 供应商分类（树形）：配置 + 纯函数适配层（无依赖，可 node --test）。
// 后端：`/api/erp/partner-categories`（zezong/partner_class_store.py）：行 {id,name,parent_id,sort,system,source}，列表按 DFS 展开并带 depth；
// 删除会级联删除所有下级分类；系统分类「未分类」不可改名 / 删除。
import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

export const CATEGORY_KINDS = {
  customer: {
    kind: 'customer',
    title: '客户分类',
    partnerLabel: '客户',
    writePerm: 'erp.customers.write',
    listPath: '/archives/customer-category',
    routeName: 'CustomerCategory',
    menuId: 'customer_category',
    tableKey: 'customer-category',
    addText: '新增一级分类',
  },
  supplier: {
    kind: 'supplier',
    title: '供应商分类',
    partnerLabel: '供应商',
    writePerm: 'erp.suppliers.write',
    listPath: '/archives/supplier-category',
    routeName: 'SupplierCategory',
    menuId: 'supplier_category',
    tableKey: 'supplier-category',
    addText: '新增一级分类',
  },
};
// 商品分类（第十一批）：后端 `/api/erp/product-categories`（zezong/goods_store.py），泽众本地维护、不写管家婆。
// 行 {id,parent_id,name,level,name_path,sort_order,source}（source='local' 是泽众新增的，空 = 管家婆同步下来的）；
// 删除不级联：有子分类 / 有商品挂在下面都拒绝；「未分类」(id=0) 不可改名 / 删除。
CATEGORY_KINDS.goods = {
  kind: 'goods',
  product: true,
  title: '商品分类',
  partnerLabel: '商品',
  writePerm: 'erp.products.write',
  listPath: '/goods/category',
  routeName: 'GoodsCategory',
  menuId: 'goods_category',
  tableKey: 'goods-category',
  addText: '新增一级分类',
  api: {
    list: '/api/erp/product-categories',
    save: '/api/erp/product-categories',
    delete: '/api/erp/product-categories/delete',
    move: '/api/erp/product-categories/move',
  },
};
export const categoryKind = (k) => CATEGORY_KINDS[k] || CATEGORY_KINDS.customer;

export function normalizeCategoryRow(raw, kind = '') {
  const r = asObj(raw);
  if (categoryKind(kind).product) {
    const id = r.id == null ? '' : str(r.id);
    return {
      id,
      name: str(r.name).trim(),
      parentId: num(r.parent_id) ? str(r.parent_id) : '',
      depth: Math.max(0, Math.floor(num(r.level)) - 1),
      system: id === '0' || str(r.name) === '未分类',
      source: str(r.source) === 'local' ? '手工' : '管家婆',
      sort: num(r.sort_order),
    };
  }
  return {
    id: r.id == null ? '' : str(r.id),
    name: str(r.name).trim(),
    parentId: str(r.parent_id),
    depth: Math.max(0, Math.floor(num(r.depth))),
    system: !!r.system || str(r.name) === '未分类',
    source: str(r.source) === 'gjp' || str(r.source) === 'guanjiapo' ? '管家婆' : '手工',
    sort: num(r.sort),
  };
}

export const normalizeCategoryRows = (rows, kind = '') => objList(rows).map((r) => normalizeCategoryRow(r, kind));

/** 某分类的所有下级 id（含多层），用来禁止「把分类挪到自己的下级里」 */
export function descendantIds(rows, id) {
  const out = new Set();
  const stack = [str(id)];
  while (stack.length) {
    const pid = stack.pop();
    for (const r of rows || []) {
      if (r.parentId === pid && !out.has(r.id)) {
        out.add(r.id);
        stack.push(r.id);
      }
    }
  }
  return out;
}

/** 上级分类下拉：排除自己和自己的下级；label 按层级缩进 */
export function parentOptions(rows, selfId = '') {
  const banned = selfId ? new Set([str(selfId), ...descendantIds(rows, selfId)]) : new Set();
  return (rows || [])
    .filter((r) => !banned.has(r.id))
    .map((r) => ({ value: r.id, label: `${'　'.repeat(r.depth)}${r.name}` }));
}

/** 关键字命中自己或任一祖先时保留（和后端 q 的口径一致），前端过滤省一次请求 */
export function filterCategories(rows, q) {
  const kw = str(q).trim().toLowerCase();
  if (!kw) return rows || [];
  const byId = new Map((rows || []).map((r) => [r.id, r]));
  const keep = new Set();
  for (const r of rows || []) {
    if (!r.name.toLowerCase().includes(kw)) continue;
    let cur = r;
    const guard = new Set();
    while (cur && !guard.has(cur.id)) {
      keep.add(cur.id);
      guard.add(cur.id);
      cur = byId.get(cur.parentId);
    }
    for (const id of descendantIds(rows, r.id)) keep.add(id);
  }
  return (rows || []).filter((r) => keep.has(r.id));
}

export function blankCategory(parentId = '') {
  return { id: '', name: '', parentId: str(parentId) };
}

/** 名称必填；同一上级下不能重名；不能挪到自己或自己的下级里；系统分类不能改名 */
export function validateCategory(form, rows) {
  const errors = { name: '', parentId: '' };
  const name = str(form.name).trim();
  const self = (rows || []).find((r) => r.id === str(form.id));
  if (!name) errors.name = '请填写分类名称';
  else if (self && self.system && name !== self.name) errors.name = `系统分类「${self.name}」不能改名`;
  else {
    const dup = (rows || []).find((r) => r.parentId === str(form.parentId) && r.name.toLowerCase() === name.toLowerCase() && r.id !== str(form.id));
    if (dup) errors.name = `同一上级下已有「${dup.name}」`;
  }
  if (form.id && str(form.parentId)) {
    if (str(form.parentId) === str(form.id) || descendantIds(rows, form.id).has(str(form.parentId))) errors.parentId = '不能把分类挪到自己或自己的下级里';
  }
  const messages = Object.values(errors).filter(Boolean);
  return { ok: messages.length === 0, errors, messages };
}

export function toCategoryPayload(form, kind) {
  if (categoryKind(kind).product) {
    // 商品分类的 id / parent_id 是数字；parent_id 一定要带（空 = 0 = 一级），否则后端会当成「不改上级」
    const out = { name: str(form.name).trim(), parent_id: Number(form.parentId || 0) };
    if (form.id) out.id = Number(form.id);
    return out;
  }
  const out = { kind: categoryKind(kind).kind, name: str(form.name).trim(), parent_id: str(form.parentId) };
  if (form.id) out.id = form.id;
  return out;
}

/** 删除时给用户看的提示：后端会连下级一起删，所以把会被删掉的下级数量说清楚 */
export function deleteWarning(rows, row, kind = '') {
  if (categoryKind(kind).product) {
    const synced = row.source === '管家婆' ? '（它是管家婆同步下来的分类，下次同步可能会再出现）' : '';
    return `确定删除分类「${row.name}」？有子分类或商品挂在下面的分类不能删除，要先把它们移走。${synced}`;
  }
  const n = descendantIds(rows, row.id).size;
  return n
    ? `确定删除分类「${row.name}」？它下面的 ${n} 个下级分类会一并删除；已归到这些分类的往来单位不会被删除。`
    : `确定删除分类「${row.name}」？`;
}
