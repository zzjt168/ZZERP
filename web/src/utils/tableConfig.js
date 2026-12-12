// 表格列配置（显隐 / 顺序 / 列宽）的存取与计算，纯函数；存储对象可注入（默认 localStorage）。
// 列定义：{ prop, label, width?, minWidth?, locked?: 'left'|'right', ... }
// locked 的列（选择、单据编号、操作）不可隐藏、不参与排序，分别钉在最左 / 最右。

export const STORAGE_PREFIX = 'zz:table:';
const emptyCfg = () => ({ order: [], hidden: [], widths: {} });

export function loadTableConfig(key, storage = globalThis.localStorage) {
  try {
    const raw = storage && storage.getItem(STORAGE_PREFIX + key);
    const j = raw ? JSON.parse(raw) : null;
    if (!j || typeof j !== 'object') return emptyCfg();
    const widths = {};
    if (j.widths && typeof j.widths === 'object') {
      for (const [k, v] of Object.entries(j.widths)) if (Number.isFinite(v) && v >= 40 && v <= 1200) widths[k] = Math.round(v);
    }
    return {
      order: Array.isArray(j.order) ? j.order.filter((x) => typeof x === 'string') : [],
      hidden: Array.isArray(j.hidden) ? j.hidden.filter((x) => typeof x === 'string') : [],
      widths,
    };
  } catch (_) {
    return emptyCfg();
  }
}

export function saveTableConfig(key, cfg, storage = globalThis.localStorage) {
  try {
    if (storage) storage.setItem(STORAGE_PREFIX + key, JSON.stringify(cfg));
  } catch (_) {
    /* 隐私模式/配额满：配置只在本次会话有效 */
  }
}

export const clearTableConfig = (key, storage = globalThis.localStorage) => {
  try {
    if (storage) storage.removeItem(STORAGE_PREFIX + key);
  } catch (_) {
    /* ignore */
  }
};

const middle = (defs) => defs.filter((d) => !d.locked);

/** 中间可配置列的当前顺序：已保存顺序里仍存在的列在前，新增列按定义顺序追加 */
export function orderedProps(defs, cfg) {
  const props = middle(defs).map((d) => d.prop);
  const known = new Set(props);
  const out = [];
  for (const p of cfg.order || []) if (known.has(p) && !out.includes(p)) out.push(p);
  for (const p of props) if (!out.includes(p)) out.push(p);
  return out;
}

/** 最终要渲染的列（含宽度覆盖）：左锁列 + 中间（按顺序、去隐藏）+ 右锁列 */
export function resolveColumns(defs, cfg) {
  const byProp = new Map(defs.map((d) => [d.prop, d]));
  const hidden = new Set(cfg.hidden || []);
  const mid = orderedProps(defs, cfg).filter((p) => !hidden.has(p)).map((p) => byProp.get(p));
  const all = [...defs.filter((d) => d.locked === 'left'), ...mid, ...defs.filter((d) => d.locked === 'right')];
  return all.map((d) => {
    const w = cfg.widths && cfg.widths[d.prop];
    return w ? { ...d, width: w, minWidth: undefined } : { ...d };
  });
}

/** 列配置面板用：[{prop,label,visible}]，按当前顺序 */
export function configurableList(defs, cfg) {
  const byProp = new Map(defs.map((d) => [d.prop, d]));
  const hidden = new Set(cfg.hidden || []);
  return orderedProps(defs, cfg).map((p) => ({ prop: p, label: byProp.get(p).label, visible: !hidden.has(p) }));
}

export function moveColumn(defs, cfg, prop, delta) {
  const order = orderedProps(defs, cfg);
  const i = order.indexOf(prop);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= order.length) return cfg;
  order.splice(j, 0, ...order.splice(i, 1));
  return { ...cfg, order };
}

/** 显隐；至少保留一列可见 */
export function toggleColumn(defs, cfg, prop, visible) {
  const hidden = new Set(cfg.hidden || []);
  if (visible) hidden.delete(prop);
  else {
    const visibleLeft = middle(defs).filter((d) => d.prop !== prop && !hidden.has(d.prop));
    if (!visibleLeft.length) return cfg;
    hidden.add(prop);
  }
  return { ...cfg, hidden: [...hidden], order: orderedProps(defs, cfg) };
}

export function setColumnWidth(cfg, prop, width) {
  const w = Math.round(Number(width));
  if (!prop || !Number.isFinite(w) || w < 40) return cfg;
  return { ...cfg, widths: { ...cfg.widths, [prop]: Math.min(w, 1200) } };
}

export const resetConfig = () => emptyCfg();
