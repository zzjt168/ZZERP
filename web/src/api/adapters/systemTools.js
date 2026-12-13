// 第十三批「高危四页 + 概况」适配层：成本重算 / 结存 / 数据备份还原 / 系统初始化 / 概况（纯函数，可 node --test）。
// 后端接口见 zezong/erp_api.py（cost-recalc / stock/closing / system/*）与 zezong/backup_store.py。
import { asArray, asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

export const COST_RECALC_PAGE = { menuId: 'cost_recalc', path: '/stock/cost-recalc', routeName: 'CostRecalc', title: '成本重算', tableKey: 'cost-recalc' };
export const CLOSING_PAGE = { menuId: 'closing', path: '/stock/closing', routeName: 'StockClosing', title: '结存', tableKey: 'stock-closing' };
export const BACKUP_PAGE = { menuId: 's_backup', path: '/settings/backup', routeName: 'SystemBackup', title: '数据备份/还原', tableKey: 'system-backup' };
export const INIT_PAGE = { menuId: 's_init', path: '/settings/init', routeName: 'SystemInit', title: '系统初始化' };
export const OVERVIEW_PAGE = { menuId: 'overview', path: '/overview', routeName: 'Overview', title: '概况' };

export const COST_RECALC_PERMS = ['erp.inventory.write', 'erp.products.write'];
export const CLOSING_VIEW_PERMS = ['erp.inventory.view', 'erp.inventory.write', 'erp.stocktake.write'];
export const CLOSING_WRITE_PERMS = ['erp.inventory.write', 'erp.stocktake.write'];
export const SYSTEM_OWNER_PERM = 'erp.operators';

export const COST_RECALC_WORD = '确认重算';
export const RESTORE_WORD = '确认还原';
export const INIT_WORD = '确认初始化';

const round = (n, d) => {
  const k = 10 ** d;
  return Math.round(n * k) / k;
};

// ───────── 成本重算 ─────────

export const COST_DIR_OPTIONS = [
  { value: 'up', label: '上调' },
  { value: 'down', label: '下调' },
  { value: 'same', label: '不变' },
];
export const COST_DIR_LABEL = { up: '上调', down: '下调', same: '不变' };

export function costDir(oldCost, newCost) {
  const d = round(num(newCost) - num(oldCost), 6);
  return d > 0 ? 'up' : d < 0 ? 'down' : 'same';
}

export function normalizeCostRow(r, i = 0) {
  const o = asObj(r);
  const oldCost = num(o.old_cost);
  const newCost = num(o.new_cost);
  const diff = round(newCost - oldCost, 4);
  const dir = costDir(oldCost, newCost);
  return {
    key: `${str(o.sku)}#${i}`,
    sku: str(o.sku),
    name: str(o.name),
    oldCost,
    newCost,
    diff,
    pct: oldCost ? round((diff / oldCost) * 100, 2) : null,
    dir,
    dirLabel: COST_DIR_LABEL[dir],
    inQty: num(o.in_qty),
  };
}

export function normalizeCostRecalc(j) {
  const o = asObj(j);
  const rows = objList(o.rows).map(normalizeCostRow);
  const count = num(o.count);
  return {
    dryRun: !!o.dry_run,
    count,
    changed: o.changed == null ? rows.filter((r) => r.dir !== 'same').length : num(o.changed),
    updated: num(o.updated),
    note: str(o.note),
    rows,
    truncated: count > rows.length,
    backup: o.backup ? normalizeBackup(o.backup) : null,
  };
}

export function filterCostRows(rows, { q = '', dir = '' } = {}) {
  const kw = str(q).trim().toLowerCase();
  return asArray(rows).filter((r) => (!dir || r.dir === dir) && (!kw || `${r.sku} ${r.name}`.toLowerCase().includes(kw)));
}

// ───────── 结存 ─────────

export function normalizeClosingRow(r, i = 0) {
  const o = asObj(r);
  return { key: `${str(o.sku)}|${str(o.warehouse)}|${i}`, sku: str(o.sku), name: str(o.name), warehouse: str(o.warehouse), qty: num(o.qty), cost: num(o.cost), amt: num(o.amt) };
}

export function normalizeClosing(j) {
  const o = asObj(j);
  const latest = asObj(o.latest);
  const hist = objList(o.history).map((h, i) => ({ key: `${str(h.at)}#${i}`, at: str(h.at), lines: num(h.sku_lines), amt: num(h.amt) }));
  return {
    history: hist,
    latest: {
      at: str(latest.at),
      lines: num(latest.lines),
      amt: num(latest.stock_amt),
      truncated: !!latest.truncated,
      rows: objList(latest.rows).map(normalizeClosingRow),
    },
    preview: { lines: num(asObj(o.preview).lines), amt: num(asObj(o.preview).stock_amt) },
    note: str(o.note),
  };
}

/** 生成快照接口返回：{at, lines, stock_amt, history[{at, sku_lines, amt}]} */
export function normalizeClosingResult(j) {
  const o = asObj(j);
  return { at: str(o.at), lines: num(o.lines), amt: num(o.stock_amt) };
}

export function filterClosingRows(rows, q = '') {
  const kw = str(q).trim().toLowerCase();
  return asArray(rows).filter((r) => !kw || `${r.sku} ${r.name} ${r.warehouse}`.toLowerCase().includes(kw));
}

// ───────── 备份 / 还原 ─────────

export const BACKUP_KIND_OPTIONS = [
  { value: 'manual', label: '手动备份' },
  { value: 'pre_restore', label: '还原前自动' },
  { value: 'pre_init', label: '初始化前自动' },
  { value: 'pre_cost_recalc', label: '成本重算前自动' },
];

export function formatBytes(n) {
  const v = num(n);
  if (v < 1024) return `${v} B`;
  if (v < 1024 * 1024) return `${(v / 1024).toFixed(1)} KB`;
  if (v < 1024 * 1024 * 1024) return `${(v / 1024 / 1024).toFixed(1)} MB`;
  return `${(v / 1024 / 1024 / 1024).toFixed(2)} GB`;
}

export function normalizeBackup(b) {
  const o = asObj(b);
  const c = asObj(o.counts);
  return {
    id: str(o.id),
    kind: str(o.kind),
    kindLabel: str(o.kind_label) || str(o.kind),
    label: str(o.label),
    createdAt: str(o.created_at),
    createdBy: str(o.created_by),
    size: num(o.size),
    sizeText: formatBytes(o.size),
    docs: num(c.documents),
    products: num(c.products),
    partners: num(c.partners),
    summary: `${num(c.documents)} 张单据 · ${num(c.products)} 个商品 · ${num(c.partners)} 个往来`,
    auto: str(o.kind) !== 'manual',
  };
}

export function normalizeCurrent(c) {
  const o = asObj(c);
  const k = asObj(o.counts);
  return {
    dbName: str(o.db_name),
    size: num(o.size),
    sizeText: formatBytes(o.size),
    products: num(k.products),
    partners: num(k.partners),
    documents: num(k.documents),
    confirmed: num(k.documents_confirmed),
    inventory: num(k.inventory),
    stockMoves: num(k.stock_moves),
    latestDocDate: str(k.latest_doc_date),
  };
}

export function normalizeEvent(e) {
  const o = asObj(e);
  const action = str(o.action);
  return {
    key: `${str(o.at)}|${action}|${str(o.id)}`,
    at: str(o.at),
    action,
    actionLabel: { backup: '备份', restore: '还原', init: '初始化' }[action] || action,
    user: str(o.user),
    ok: o.ok !== false,
    detail: [str(o.id), str(o.mode), str(o.label), str(o.error)].filter(Boolean).join(' · '),
  };
}

export function normalizeBackupList(j) {
  const o = asObj(j);
  return {
    rows: objList(o.rows).map(normalizeBackup),
    current: normalizeCurrent(o.current),
    events: objList(o.events).map(normalizeEvent),
  };
}

export function filterBackups(rows, { q = '', kind = '' } = {}) {
  const kw = str(q).trim().toLowerCase();
  return asArray(rows).filter((r) => (!kind || r.kind === kind) && (!kw || `${r.id} ${r.label} ${r.createdBy} ${r.kindLabel}`.toLowerCase().includes(kw)));
}

export function normalizeRestorePreview(j) {
  const o = asObj(j);
  return {
    backup: normalizeBackup(o.backup),
    current: normalizeCurrent(o.current),
    rows: objList(o.rows).map((r) => ({ key: str(r.key), label: str(r.label), current: num(r.current), backup: num(r.backup), delta: num(r.backup) - num(r.current) })),
    warnings: asArray(o.warnings).map(str).filter(Boolean),
  };
}

/** 距最近一次备份多久：用于提示「还没有备份 / 备份已很旧」 */
export function backupFreshness(latestCreatedAt, now = new Date()) {
  const s = str(latestCreatedAt);
  if (!s) return { level: 'none', text: '还没有任何备份，建议先备份一次' };
  const t = new Date(s.replace(' ', 'T'));
  if (Number.isNaN(t.getTime())) return { level: 'none', text: '备份时间无法识别' };
  const days = Math.floor((now.getTime() - t.getTime()) / 86400000);
  if (days >= 7) return { level: 'old', text: `最近一次备份是 ${days} 天前，建议先备份一次` };
  return { level: 'fresh', text: days <= 0 ? '今天已有备份' : `最近一次备份是 ${days} 天前` };
}

// ───────── 系统初始化 ─────────

export const INIT_TABLE_LABELS = {
  adjust_lines: '调价 / 成本调整单明细',
  adjust_docs: '调价 / 成本调整单',
  doc_shares: '单据分享链接',
  document_lines: '单据明细',
  stock_moves: '库存流水',
  documents: '单据',
  inventory: '库存',
  product_stock_wh: '分仓库存缓存',
  product_units: '商品单位 / 换算',
  product_prices: '商品多价格',
  product_bounds: '库存上下限',
  products: '商品',
  product_categories: '商品分类',
  partners: '客户 / 供应商',
};

export function normalizeInitStatus(j) {
  const o = asObj(j);
  const modes = asObj(o.modes);
  return {
    ...normalizeCurrent(o),
    hasBusiness: !!o.has_business,
    hasArchives: !!o.has_archives,
    latestBackup: o.latest_backup ? normalizeBackup(o.latest_backup) : null,
    modes: Object.keys(modes).map((k) => ({ value: k, label: str(modes[k].label), desc: str(modes[k].desc) })),
  };
}

export function normalizeInitPreview(j) {
  const o = asObj(j);
  const rows = objList(o.rows).map((r) => ({ key: str(r.table), table: str(r.table), label: INIT_TABLE_LABELS[r.table] || str(r.table), rows: num(r.rows) }));
  return {
    mode: str(o.mode),
    label: str(o.label),
    desc: str(o.desc),
    rows,
    totalRows: num(o.total_rows),
    keep: asArray(o.keep).map(str).filter(Boolean),
  };
}

export function normalizeInitResult(j) {
  const o = asObj(j);
  const d = asObj(o.deleted);
  return {
    label: str(o.label),
    total: num(o.total_deleted),
    deleted: Object.keys(d).map((t) => ({ key: t, label: INIT_TABLE_LABELS[t] || t, rows: num(d[t]) })).filter((x) => x.rows > 0),
    backup: o.pre_backup ? normalizeBackup(o.pre_backup) : null,
  };
}

/** 初始化需要勾选哪些风险提示（与后端 system_init 的守卫一致） */
export function initAcks({ mode, hasBusiness, hasArchives }) {
  const acks = [];
  if (hasBusiness) acks.push({ key: 'ack_business', label: '我知道会清空已有的单据、库存与库存流水，且无法单独撤销（只能整库还原到备份点）' });
  if (mode === 'all' && hasArchives) acks.push({ key: 'ack_archives', label: '我知道还会清空商品、分类与客户 / 供应商档案' });
  acks.push({ key: 'ack_backup', label: '我知道执行前系统会自动备份，备份点在「数据备份/还原」里' });
  return acks;
}

// ───────── 二次确认 ─────────

/**
 * 危险操作能否放行：确认词必须一字不差、额外要输入的内容（如账套库名）一致、所有勾选项都勾上。
 * word 为空 = 不要求输入（只勾选）。
 */
export function dangerReady({ word = '', typed = '', extra = '', extraTyped = '', acks = [], checked = {} } = {}) {
  if (word && str(typed).trim() !== word) return false;
  if (extra && str(extraTyped).trim() !== extra) return false;
  return asArray(acks).every((a) => !!checked[a.key]);
}

// ───────── 概况 ─────────

export const OVERVIEW_PERIODS = [
  { value: 'all', label: '全部' },
  { value: 'yesterday', label: '昨日' },
  { value: 'today', label: '今日' },
  { value: 'week', label: '本周' },
  { value: 'month', label: '本月' },
  { value: 'quarter', label: '本季' },
  { value: 'year', label: '本年' },
];
export const OVERVIEW_TREND_METRICS = [
  { value: 'profit', label: '利润' },
  { value: 'revenue', label: '收入' },
  { value: 'sales_cost', label: '销售成本' },
  { value: 'expense', label: '费用' },
  { value: 'margin', label: '毛利率' },
];

export function periodPrefix(p) {
  return { all: '', yesterday: '昨日', today: '今日', week: '本周', month: '本月', quarter: '本季', year: '本年' }[p] ?? '';
}

export function momText(v) {
  if (v == null || Number.isNaN(Number(v))) return '月环比 —';
  const n = Number(v);
  return `月环比 ${n > 0 ? '+' : ''}${n.toFixed(2)}%`;
}

export function normalizeOverview(j) {
  const o = asObj(j);
  const w = asObj(o.widgets);
  const k = asObj(w.kpi || o.kpi);
  const mom = asObj(k.mom);
  const arap = asObj(w.arap);
  const rank = (a) => objList(a).map((r, i) => ({ key: `${i}`, rank: num(r.rank) || i + 1, name: str(r.name), balance: num(r.balance) }));
  const today = asObj(w.sales_today);
  return {
    company: str(o.company),
    updatedAt: str(w.updated_at),
    kpi: {
      profit: num(k.profit != null ? k.profit : k.profit_amt),
      revenue: num(k.revenue != null ? k.revenue : k.sales_amt),
      salesCost: num(k.sales_cost),
      expense: num(k.expense != null ? k.expense : k.expense_amt),
      mom: { profit: mom.profit, revenue: mom.revenue, salesCost: mom.sales_cost, expense: mom.expense },
      costMissing: !!k.cost_missing,
      formula: str(k.kpi_formula) || '收入=销售−退货+其他入库；成本=销售成本−退货成本；费用=费用单+其他出库；利润=收入−成本−费用',
    },
    trend: objList(w.trend_days).map((p) => ({
      label: str(p.label) || str(p.d),
      profit: num(p.profit),
      revenue: num(p.revenue),
      sales_cost: num(p.sales_cost),
      expense: num(p.expense),
      margin: num(p.margin),
    })),
    accounts: rank(w.accounts).map((a, i) => ({ ...a, rank: i + 1 })),
    accountTotal: num(w.account_total),
    ar: rank(arap.ar),
    ap: rank(arap.ap),
    arTotal: num(arap.ar_total),
    apTotal: num(arap.ap_total),
    today: { amt: num(today.amt), qty: num(today.qty), bills: num(today.bills) },
    hot: objList(w.hot_products).map((r, i) => ({ key: `${i}`, rank: i + 1, name: str(r.name), sku: str(r.sku), qty: num(r.qty), amt: num(r.amt) })),
  };
}

/** 趋势折线点（SVG 坐标）。空数据返回 []。 */
export function trendPoints(trend, metric, { w = 640, h = 160, pad = 16 } = {}) {
  const pts = asArray(trend);
  const vals = pts.map((p) => num(asObj(p)[metric]));
  if (!vals.length) return [];
  const min = Math.min(...vals, 0);
  const max = Math.max(...vals, 0);
  const span = max - min || 1;
  const step = vals.length > 1 ? (w - pad * 2) / (vals.length - 1) : 0;
  return vals.map((v, i) => ({
    x: round(pad + i * step, 1),
    y: round(pad + (1 - (v - min) / span) * (h - pad * 2), 1),
    v,
    label: str(asObj(pts[i]).label),
  }));
}
