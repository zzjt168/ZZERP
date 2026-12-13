// 调价单 / 成本调整单：纯函数适配层（无依赖，可 node --test）。
// 后端：`/api/erp/adjust-docs`（zezong/adjust_store.py）。草稿 + 确认两步，确认前不动商品价格 / 库存成本；
// 撤销只在「之后没被别的单据改过」时允许。
import { asArray, asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

export const ADJUST_KINDS = {
  price: {
    kind: 'price',
    menuId: 'price_adjust',
    title: '调价单',
    group: '商品管理',
    listPath: '/goods/price-adjust',
    routeName: 'PriceAdjust',
    writePerms: ['erp.products.write', 'erp.operators'],
    deny: '没有调价权限（需商品维护权限）',
    addText: '新增调价单',
    tableKey: 'adjust_price',
    hint: '确认后才会修改商品档案的零售价 / 批发价 / 进货价；留空的价格不改。不动库存、不动成本。',
  },
  cost: {
    kind: 'cost',
    menuId: 'cost_adjust',
    title: '成本调整单',
    group: '库存管理',
    listPath: '/stock/cost-adjust',
    routeName: 'CostAdjust',
    writePerms: ['erp.inventory.write', 'erp.operators'],
    deny: '没有成本调整权限（仅仓库 / 老板可开）',
    addText: '新增成本调整单',
    tableKey: 'adjust_cost',
    hint: '确认后才会修改库存加权成本（不改数量）；调整金额 = 数量 ×（新成本 − 旧成本）。',
  },
};

export const adjustKind = (k) => ADJUST_KINDS[k] || ADJUST_KINDS.price;

export const ADJUST_STATUS = {
  draft: { label: '草稿', tone: 'warn' },
  confirmed: { label: '已确认', tone: 'success' },
  void: { label: '已作废', tone: 'muted' },
};

export const ADJUST_STATUS_OPTIONS = [
  { value: 'draft', label: '草稿' },
  { value: 'confirmed', label: '已确认' },
  { value: 'void', label: '已作废' },
];

const opt = (v) => (v === null || v === undefined || v === '' ? null : num(v));

export function normalizeAdjustLine(raw) {
  const l = asObj(raw);
  return {
    id: l.id == null ? null : l.id,
    sku: str(l.sku),
    name: str(l.product_name),
    unit: str(l.unit),
    warehouse: str(l.warehouse),
    oldPrice: opt(l.old_price),
    oldTrade: opt(l.old_trade),
    oldCost: opt(l.old_cost),
    newPrice: opt(l.new_price),
    newTrade: opt(l.new_trade),
    newCost: opt(l.new_cost),
    qty: num(l.qty),
    deltaAmt: num(l.delta_amt),
    note: str(l.note),
  };
}

export function normalizeAdjustDoc(raw) {
  const d = asObj(raw);
  const st = ADJUST_STATUS[d.status] || { label: str(d.status), tone: 'muted' };
  return {
    id: d.id == null ? null : d.id,
    kind: str(d.kind),
    docNo: str(d.doc_no),
    docDate: str(d.doc_date),
    status: str(d.status),
    statusLabel: st.label,
    tone: st.tone,
    remark: str(d.remark),
    createdBy: str(d.created_by),
    confirmedBy: str(d.confirmed_by),
    confirmedAt: str(d.confirmed_at),
    lineCount: num(d.line_count != null ? d.line_count : asArray(d.lines).length),
    deltaAmt: d.delta_amt != null ? num(d.delta_amt) : objList(d.lines).reduce((s, l) => s + num(l.delta_amt), 0),
    skus: str(d.skus),
    lines: objList(d.lines).map(normalizeAdjustLine),
  };
}

/** 日期区间 / 状态前端兜底过滤（后端已按 status / q 筛过；日期由前端筛） */
export function filterAdjusts(rows, { range = [], status = '' } = {}) {
  const [from, to] = asArray(range);
  return asArray(rows).filter((r) => {
    if (status && r.status !== status) return false;
    if (from && r.docDate < from) return false;
    if (to && r.docDate > to) return false;
    return true;
  });
}

export const summarizeAdjusts = (rows) => ({ count: asArray(rows).length, lines: asArray(rows).reduce((s, r) => s + num(r.lineCount), 0) });

export const blankAdjustLine = (kind) => ({
  key: Math.random().toString(36).slice(2, 10),
  sku: '',
  name: '',
  unit: '',
  warehouse: '',
  curPrice: null,
  curTrade: null,
  curCost: null,
  qty: 0,
  newPrice: null,
  newTrade: null,
  newCost: null,
  note: '',
  kind,
});

export const blankAdjust = (today) => ({ id: null, docNo: '', docDate: today, remark: '', status: 'draft', lines: [] });

/** 草稿 → 表单（带上每行「当前值」用于显示；已存的旧值用 old*） */
export function adjustToForm(doc, kind) {
  return {
    id: doc.id,
    docNo: doc.docNo,
    docDate: doc.docDate,
    remark: doc.remark,
    status: doc.status,
    lines: doc.lines.map((l) => ({
      ...blankAdjustLine(kind),
      sku: l.sku,
      name: l.name,
      unit: l.unit,
      warehouse: l.warehouse,
      curPrice: l.oldPrice,
      curTrade: l.oldTrade,
      curCost: l.oldCost,
      qty: l.qty,
      newPrice: l.newPrice,
      newTrade: l.newTrade,
      newCost: l.newCost,
      note: l.note,
    })),
  };
}

const filled = (v) => v !== null && v !== undefined && v !== '' && Number.isFinite(Number(v));

export function validateAdjust(kind, form) {
  const errors = { general: '', lines: {} };
  const rows = asArray(form.lines).filter((l) => l.sku);
  if (!rows.length) errors.general = '请至少添加一行明细';
  const seen = new Set();
  asArray(form.lines).forEach((l, i) => {
    if (!l.sku) return;
    const key = `${l.sku}|${kind === 'cost' ? l.warehouse : ''}`;
    if (seen.has(key)) {
      errors.lines[i] = '该商品已在明细里';
      return;
    }
    seen.add(key);
    if (kind === 'price') {
      if (![l.newPrice, l.newTrade, l.newCost].some(filled)) errors.lines[i] = '至少填一个新价格';
      else if ([l.newPrice, l.newTrade, l.newCost].some((v) => filled(v) && Number(v) < 0)) errors.lines[i] = '价格不能为负数';
    } else if (!l.warehouse) errors.lines[i] = '请选择仓库';
    else if (!filled(l.newCost) || Number(l.newCost) < 0) errors.lines[i] = '请填写不小于 0 的新成本';
  });
  return { ok: !errors.general && !Object.keys(errors.lines).length, errors };
}

export function toAdjustPayload(kind, form) {
  return {
    kind,
    id: form.id || undefined,
    doc_date: form.docDate,
    remark: str(form.remark).trim(),
    lines: asArray(form.lines)
      .filter((l) => l.sku)
      .map((l) =>
        kind === 'price'
          ? { sku: l.sku, new_price: filled(l.newPrice) ? Number(l.newPrice) : null, new_trade: filled(l.newTrade) ? Number(l.newTrade) : null, new_cost: filled(l.newCost) ? Number(l.newCost) : null, note: str(l.note) }
          : { sku: l.sku, warehouse: l.warehouse, new_cost: filled(l.newCost) ? Number(l.newCost) : null, note: str(l.note) },
      ),
  };
}

/** 成本调整预估调整金额（草稿期间按当前库存数量 × 差价；确认时后端会按最新数量重算） */
export const estimateDelta = (l) => (filled(l.newCost) && l.curCost != null ? Math.round(num(l.qty) * (Number(l.newCost) - num(l.curCost)) * 10000) / 10000 : 0);

/** 库存行 → 成本调整可选项 */
export function stockPickOptions(stockRows) {
  return asArray(stockRows)
    .filter((r) => r.sku && r.qty !== 0)
    .map((r) => ({
      value: `${r.sku}|${r.warehouse}`,
      label: `${r.sku}  ${r.name} @ ${r.warehouse}（库存 ${r.qty}，成本 ${r.cost}）`,
      sku: r.sku,
      name: r.name,
      unit: r.unit,
      warehouse: r.warehouse,
      qty: r.qty,
      cost: r.cost,
    }));
}

export function normalizeAdjustProduct(raw) {
  const p = asObj(raw);
  return { sku: str(p.sku), name: str(p.name), unit: str(p.unit), price: num(p.price), trade: num(p.trade_price), cost: num(p.cost) };
}
