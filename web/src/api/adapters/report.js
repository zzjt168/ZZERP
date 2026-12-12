// 报表类页面（销售 / 进货 / 库存汇总、明细、利润）：配置 + 纯函数适配层（无依赖，可 node --test）。
// 一份配置 REPORT_KINDS 同时决定：接口与参数、维度切换、列、合计栏、导出；新增一种报表只加一项配置。
// 后端：`/api/erp/analysis`、`/api/erp/sales-report`、`/api/erp/purchase-report`、`/api/erp/profit-analysis`、`/api/erp/warehouse-summary`
// 都只认已过账单据（basis=confirmed_only），期间只有命名区间（今天 / 本周 / 本月 …），没有自定义日期。
import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';
import { matchKeyword } from '../../utils/tableSort.js';

export const PERIOD_OPTIONS = [
  { value: 'today', label: '今天' },
  { value: 'yesterday', label: '昨天' },
  { value: 'week', label: '本周' },
  { value: 'last_week', label: '上周' },
  { value: 'month', label: '本月' },
  { value: 'last_month', label: '上月' },
  { value: 'quarter', label: '本季' },
  { value: 'year', label: '本年' },
  { value: 'last_year', label: '去年' },
  { value: 'all', label: '不限日期' },
];
export const DEFAULT_PERIOD = 'month';
export const periodLabel = (v) => (PERIOD_OPTIONS.find((o) => o.value === (v || DEFAULT_PERIOD)) || PERIOD_OPTIONS[4]).label;

const c = (prop, label, o = {}) => ({ prop, label, type: 'text', ...o });
const money = (prop, label, o = {}) => c(prop, label, { type: 'money', width: 120, align: 'right', ...o });
const qty = (prop, label, o = {}) => c(prop, label, { type: 'qty', width: 110, align: 'right', ...o });
const int = (prop, label, o = {}) => c(prop, label, { type: 'int', width: 90, align: 'right', ...o });
const pct = (prop, label, o = {}) => c(prop, label, { type: 'pct', width: 90, align: 'right', ...o });
const t = (label, from, type = 'money', o = {}) => ({ label, from, type, ...o });

const SALES_DIMS = [
  { value: 'partner', label: '按客户' },
  { value: 'product', label: '按商品' },
  { value: 'salesperson', label: '按业务员' },
  { value: 'partner_category', label: '按客户分类' },
];
const DIM_NAME = { partner: '客户名称', product: '商品名称', salesperson: '业务员', partner_category: '客户分类' };

const base = (o) => ({
  group: '报表',
  periodAware: true,
  dim: null,
  limit: 500,
  hint: '',
  totalsFrom: 'totals',
  totals: [],
  // 前端筛选标签：[{ key, label, options: [{ value, label }], test(row, value) }]；选「全部」不过滤
  chips: [],
  // 接口行 → 页面行之前的整体转换（如按仓库汇总预警）
  transform: null,
  // 列表行点击跳转（有 rowPath 才可点）；extraProps 是不显示但 rowPath 要用的字段
  rowPath: null,
  extraProps: [],
  // 触顶 limit 时提示缩小范围
  truncatable: false,
  ...o,
});

// 订单执行表（销售 / 进货共用列）：执行进度来自后端 order-exec
const execCols = (partnerLabel) => [
  c('doc_no', '订单编号', { width: 170, locked: 'left', card: 'title' }),
  c('doc_date', '业务日期', { width: 116, type: 'date' }),
  c('partner_name', partnerLabel, { width: 180, card: 'sub' }),
  c('salesperson', '业务员', { width: 100 }),
  c('warehouse', '仓库', { width: 100 }),
  c('exec_state', '执行状态', { width: 100 }),
  qty('order_qty', '订货数量'),
  qty('fulfilled_qty', '已转数量'),
  qty('open_qty', '未转数量', { card: 'sub' }),
  money('order_amt', '订货金额'),
  money('fulfilled_amt', '已转金额'),
  money('open_amt', '未转金额'),
  int('days_open', '未结天数'),
  int('bill_count', '转单数'),
  pct('exec_pct', '执行进度'),
];
const execChips = [
  {
    key: 'state',
    label: '执行',
    options: [
      { value: 'open', label: '未完成' },
      { value: 'done', label: '已完成' },
    ],
    test: (r, v) => (v === 'open' ? r.open_qty > 0.0001 : r.open_qty <= 0.0001),
  },
];
const execTotals = [t('订货金额', 'order_amt', 'money', { sum: true }), t('已转金额', 'fulfilled_amt', 'money', { sum: true }), t('未转金额', 'open_amt', 'money', { sum: true }), t('未转数量', 'open_qty', 'qty', { sum: true })];

export const REPORT_KINDS = {
  sales_analysis: base({
    key: 'sales_analysis',
    menuId: 'sales_analysis',
    title: '销售分析',
    group: '销售管理',
    listPath: '/reports/sales',
    routeName: 'ReportSales',
    api: '/api/erp/analysis',
    params: ({ period, dim }) => ({ kind: 'sales', period, dim }),
    dim: { param: 'dim', label: '维度', options: SALES_DIMS, default: 'partner' },
    totalsFrom: 'kpis',
    totals: [t('销售额', 'sales_amt'), t('销售成本', 'sales_cost', 'money', { cost: true }), t('毛利', 'gross_profit', 'money', { cost: true }), t('毛利率', 'margin_pct', 'pct', { cost: true }), t('回款', 'receipt_amt')],
    hint: '实际销售 = 销售出库 − 销售退货；毛利 = 实际销售 − 销售成本。只含已过账单据，草稿不计。',
    columns: (dim) => [
      c('name', DIM_NAME[dim] || '名称', { width: 220, locked: 'left', card: 'title' }),
      ...(dim === 'product' ? [c('sku', '商品编号', { width: 140 })] : []),
      int('sales_count', '销售笔数'),
      qty('qty', '实际数量'),
      money('out_amt', '出库金额'),
      money('ret_amt', '退货金额'),
      money('sales_amt', '实际销售额', { card: 'sub' }),
      money('sales_cost', '销售成本', { cost: true }),
      money('gross_profit', '销售毛利', { cost: true, card: 'sub' }),
      pct('margin_pct', '毛利率', { cost: true }),
      pct('share_pct', '占比'),
      ...(dim === 'partner' ? [money('ar_balance', '应收余额'), money('receipt_amt', '回款金额')] : []),
    ],
  }),
  purchase_analysis: base({
    key: 'purchase_analysis',
    menuId: 'purchase_analysis',
    title: '进货分析',
    group: '进货管理',
    listPath: '/reports/purchase',
    routeName: 'ReportPurchase',
    api: '/api/erp/analysis',
    params: ({ period }) => ({ kind: 'purchase', period }),
    totalsFrom: 'kpis',
    totals: [t('进货金额', 'amt'), t('进货数量', 'qty', 'qty'), t('进退金额', 'ret_amt'), t('单据数', 'bills', 'int')],
    hint: '按商品汇总已过账进货单（含进货退货冲减）。',
    columns: () => [
      c('product_name', '商品名称', { width: 220, locked: 'left', card: 'title' }),
      c('sku', '商品编号', { width: 140 }),
      c('category', '商品分类', { width: 120 }),
      c('brand', '品牌', { width: 110 }),
      c('unit', '单位', { width: 80 }),
      qty('qty', '进货数量', { card: 'sub' }),
      money('amt', '进货金额', { card: 'sub' }),
      money('avg_price', '均价', { width: 100 }),
    ],
  }),
  sales_detail: base({
    key: 'sales_detail',
    menuId: 'r_sales_detail',
    title: '销售明细表',
    group: '销售管理',
    listPath: '/reports/sales-detail',
    routeName: 'ReportSalesDetail',
    api: '/api/erp/sales-report',
    limit: 2000,
    params: ({ period, limit }) => ({ kind: 'detail', period, limit }),
    totals: [t('销售金额', 'sales_amt'), t('实际数量', 'actual_qty', 'qty'), t('毛利', 'gross', 'money', { cost: true })],
    hint: '逐行列出已过账销售单 / 销退单明细，最多 2000 行；草稿不计。',
    columns: () => [
      c('doc_no', '单据编号', { width: 170, locked: 'left', card: 'title' }),
      c('doc_date', '业务日期', { width: 116, type: 'date' }),
      c('doc_type_name', '单据类型', { width: 100 }),
      c('partner_name', '客户', { width: 180, card: 'sub' }),
      c('salesperson', '业务员', { width: 100 }),
      c('sku', '商品编号', { width: 130 }),
      c('product_name', '商品名称', { width: 200 }),
      c('unit', '单位', { width: 70 }),
      qty('sale_qty', '销售数量'),
      money('sale_price', '销售单价', { width: 100 }),
      money('sale_amt', '销售金额'),
      qty('ret_qty', '退货数量'),
      money('ret_amt', '退货金额'),
      qty('actual_qty', '实际数量'),
      money('actual_amt', '实际金额', { card: 'sub' }),
      money('cost_total', '成本金额', { cost: true }),
      money('gross_profit', '销售毛利', { cost: true }),
      pct('margin_pct', '毛利率', { cost: true }),
      c('warehouse', '仓库', { width: 100 }),
      c('remark', '备注', { width: 160 }),
    ],
  }),
  purchase_detail: base({
    key: 'purchase_detail',
    menuId: 'r_purchase_detail',
    title: '进货明细表',
    group: '进货管理',
    listPath: '/reports/purchase-detail',
    routeName: 'ReportPurchaseDetail',
    api: '/api/erp/purchase-report',
    limit: 2000,
    params: ({ period, limit }) => ({ kind: 'detail', period, limit }),
    totals: [t('实际进货金额', 'purchase_amt'), t('实际进货数量', 'purchase_qty', 'qty')],
    hint: '逐行列出已过账进货单 / 进货退货单明细，最多 2000 行；草稿不计。',
    columns: () => [
      c('doc_no', '单据编号', { width: 170, locked: 'left', card: 'title' }),
      c('doc_date', '业务日期', { width: 116, type: 'date' }),
      c('doc_type_name', '单据类型', { width: 110 }),
      c('partner_name', '供应商', { width: 180, card: 'sub' }),
      c('salesperson', '经手人', { width: 100 }),
      c('warehouse', '入库仓库', { width: 100 }),
      c('sku', '商品编号', { width: 130 }),
      c('product_name', '商品名称', { width: 200 }),
      c('unit', '单位', { width: 70 }),
      qty('in_qty', '进货数量'),
      money('in_price', '进货单价', { width: 100 }),
      money('in_amt', '进货金额'),
      qty('ret_qty', '退货数量'),
      money('ret_amt', '退货金额'),
      qty('purchase_qty', '实际数量'),
      money('purchase_amt', '实际金额', { card: 'sub' }),
      c('remark', '备注', { width: 160 }),
    ],
  }),
  sales_daily: base({
    key: 'sales_daily',
    menuId: 'r_sales_daily',
    title: '销售日报',
    group: '销售管理',
    listPath: '/reports/sales-daily',
    routeName: 'ReportSalesDaily',
    api: '/api/erp/sales-report',
    params: ({ period, dim }) => ({ kind: 'daily', period, granularity: dim }),
    dim: {
      param: 'granularity',
      label: '粒度',
      default: 'day',
      options: [
        { value: 'day', label: '按日' },
        { value: 'week', label: '按周' },
        { value: 'month', label: '按月' },
        { value: 'quarter', label: '按季' },
        { value: 'year', label: '按年' },
      ],
    },
    totals: [t('出库金额', 'out_amt'), t('退货金额', 'ret_amt'), t('实际销售', 'sales_amt'), t('销售成本', 'cost', 'money', { cost: true }), t('毛利', 'gross', 'money', { cost: true })],
    hint: '按日 / 周 / 月 / 季 / 年汇总已过账销售出库与销退。',
    columns: () => [
      c('day', '日期', { width: 130, locked: 'left', card: 'title' }),
      int('out_cnt', '出库单'),
      int('ret_cnt', '销退单'),
      qty('out_qty', '出库数量'),
      qty('ret_qty', '销退数量'),
      money('out_amt', '出库金额'),
      money('ret_amt', '销退金额'),
      money('sales_amt', '实际销售', { card: 'sub' }),
      money('cost', '销售成本', { cost: true }),
      money('gross_profit', '销售毛利', { cost: true, card: 'sub' }),
    ],
  }),
  sales_rank: base({
    key: 'sales_rank',
    menuId: 'r_sales_rank',
    title: '销售排行报表',
    group: '销售管理',
    listPath: '/reports/sales-rank',
    routeName: 'ReportSalesRank',
    api: '/api/erp/sales-report',
    params: ({ period, dim }) => ({ kind: 'rank', period, rank_dim: dim, order_by: 'amt' }),
    dim: {
      param: 'rank_dim',
      label: '排行',
      default: 'product',
      options: [
        { value: 'product', label: '商品排行' },
        { value: 'partner', label: '客户排行' },
        { value: 'salesperson', label: '业务员排行' },
      ],
    },
    totals: [t('实际销售额', 'sales_amt')],
    hint: '按实际销售额（出库 − 销退）排名，只含已过账单据。',
    columns: (dim) =>
      dim === 'product'
        ? [
            int('rank', '排名', { width: 70, locked: 'left', card: 'sub' }),
            c('name', '商品名称', { width: 220, card: 'title' }),
            c('sku', '商品编号', { width: 140 }),
            c('brand', '品牌', { width: 110 }),
            c('base_unit', '单位', { width: 80 }),
            qty('base_qty', '销售数量'),
            money('avg_price', '均价', { width: 100 }),
            money('sales_amt', '实际销售额', { card: 'sub' }),
            qty('on_hand', '实际库存'),
            qty('available', '可用库存'),
            pct('share_pct', '占比'),
          ]
        : [
            int('rank', '排名', { width: 70, locked: 'left', card: 'sub' }),
            c('name', dim === 'partner' ? '客户名称' : '业务员', { from: 'dim_name', width: 220, card: 'title' }),
            int('bill_cnt', '销售笔数'),
            qty('base_qty', '销售数量'),
            money('sales_amt', '实际销售额', { card: 'sub' }),
            pct('share_pct', '占比'),
          ],
  }),
  warehouse_summary: base({
    key: 'warehouse_summary',
    menuId: 'warehouse_summary',
    title: '仓库库存汇总',
    group: '库存管理',
    listPath: '/stock/warehouse-summary',
    routeName: 'WarehouseSummary',
    api: '/api/erp/warehouse-summary',
    periodAware: false,
    params: () => ({}),
    totals: [t('SKU 数', 'sku_count', 'int', { sum: true }), t('实际库存', 'stock_qty', 'qty', { sum: true }), t('订单占用', 'reserved_qty', 'qty', { sum: true }), t('可用库存', 'available_qty', 'qty', { sum: true }), t('存货金额', 'stock_amt', 'money', { sum: true, cost: true })],
    hint: '实际 = 已过账账面；占用 = 已过账销售订单未发量（草稿不占）；可用 = 实际 − 占用。',
    columns: () => [
      c('warehouse', '仓库', { width: 200, locked: 'left', card: 'title' }),
      int('sku_count', 'SKU 数', { card: 'sub' }),
      qty('stock_qty', '实际库存', { card: 'sub' }),
      qty('reserved_qty', '订单占用'),
      qty('available_qty', '可用库存'),
      money('stock_amt', '存货金额', { cost: true }),
    ],
  }),
  profit: base({
    key: 'profit',
    menuId: 'r_profit_analysis',
    title: '利润分析',
    group: '报表中心',
    listPath: '/reports/profit',
    routeName: 'ReportProfit',
    api: '/api/erp/profit-analysis',
    params: ({ period, dim, limit }) => ({ period, dim, limit }),
    dim: {
      param: 'dim',
      label: '维度',
      default: 'salesperson',
      options: [
        { value: 'salesperson', label: '按业务员' },
        { value: 'partner', label: '按客户' },
        { value: 'product', label: '按商品' },
      ],
    },
    totals: [t('实际销售额', 'amt'), t('销售成本', 'cost_amt', 'money', { cost: true }), t('销售毛利', 'gross', 'money', { cost: true }), t('毛利率', 'margin_pct', 'pct', { cost: true })],
    hint: '已过账销售 − 销退；毛利 = 金额 − 成本。成本未同步时毛利率偏高，勿作决算。',
    columns: (dim) => [
      c('dim_name', dim === 'partner' ? '客户' : dim === 'product' ? '商品编号' : '业务员', { width: 200, locked: 'left', card: dim === 'product' ? 'sub' : 'title' }),
      ...(dim === 'product' ? [c('product_name', '商品名称', { width: 220, card: 'title' })] : []),
      int('bill_cnt', '销售笔数'),
      qty('qty', '实际数量'),
      money('amt', '实际销售额', { card: 'sub' }),
      money('cost_amt', '销售成本', { cost: true }),
      money('gross', '销售毛利', { cost: true, card: 'sub' }),
      pct('margin_pct', '毛利率', { cost: true }),
      pct('share_pct', '占比'),
    ],
  }),
};

Object.assign(REPORT_KINDS, {
  so_exec: base({
    key: 'so_exec',
    menuId: 'so_exec',
    title: '销售订单执行表',
    group: '销售管理',
    listPath: '/reports/so-exec',
    routeName: 'ReportSoExec',
    api: '/api/erp/order-exec',
    periodAware: false,
    limit: 2000,
    truncatable: true,
    params: ({ limit }) => ({ type: 'so', limit }),
    chips: execChips,
    totals: execTotals,
    extraProps: ['order_id'],
    rowPath: (r) => `/sales/orders/${r.order_id}`,
    hint: '销售订单的执行进度：已转销售单数量 / 金额、未转剩余、未结天数。点行打开订单。「未完成」= 还有未转数量。',
    columns: () => execCols('客户'),
  }),
  po_exec: base({
    key: 'po_exec',
    menuId: 'po_exec',
    title: '进货订单执行表',
    group: '进货管理',
    listPath: '/reports/po-exec',
    routeName: 'ReportPoExec',
    api: '/api/erp/order-exec',
    periodAware: false,
    limit: 2000,
    truncatable: true,
    params: ({ limit }) => ({ type: 'po', limit }),
    chips: execChips,
    totals: execTotals,
    extraProps: ['order_id'],
    rowPath: (r) => `/purchase/orders/${r.order_id}`,
    hint: '进货订单的执行进度：已转进货单数量 / 金额、未转剩余、未结天数。点行打开订单。',
    columns: () => execCols('供应商'),
  }),
  open_orders: base({
    key: 'open_orders',
    menuId: 'r_open_orders',
    title: '未完成订单表',
    group: '报表中心',
    listPath: '/reports/open-orders',
    routeName: 'ReportOpenOrders',
    api: '/api/erp/biz-report',
    periodAware: false,
    truncatable: true,
    params: ({ limit }) => ({ kind: 'r_open_orders', limit }),
    extraProps: ['doc_type', 'id'],
    rowPath: (r) => (r.doc_type === 'po' ? `/purchase/orders/${r.rawId}` : `/sales/orders/${r.rawId}`),
    totals: [t('订单数', 'count', 'int', { count: true }), t('金额', 'amt', 'money', { sum: true })],
    hint: '销售订单 + 进货订单里还没转完的（已过账 / 部分调用）。点行打开订单。',
    columns: () => [
      c('doc_no', '订单编号', { width: 170, locked: 'left', card: 'title' }),
      c('type_label', '类型', { width: 100 }),
      c('doc_date', '业务日期', { width: 116, type: 'date' }),
      c('partner_name', '往来', { width: 180, card: 'sub' }),
      c('warehouse', '仓库', { width: 100 }),
      c('salesperson', '业务员', { width: 100 }),
      c('state', '状态', { width: 100 }),
      qty('qty', '数量'),
      money('amt', '金额', { card: 'sub' }),
      c('remark', '备注', { width: 180 }),
    ],
  }),
  stock_warning: base({
    key: 'stock_warning',
    menuId: 'stock_warning',
    title: '库存预警',
    group: '库存管理',
    listPath: '/stock/warning',
    routeName: 'StockWarning',
    api: '/api/erp/low-stock',
    periodAware: false,
    limit: 2000,
    truncatable: true,
    params: ({ limit }) => ({ limit }),
    transform: (rows) => rows.map((r) => ({ ...r, gap: Math.max(0, num(r.warn_qty) - num(r.stock_qty)) })),
    totals: [t('预警商品', 'sku', 'int', { count: true }), t('预警库存合计', 'stock_qty', 'qty', { sum: true }), t('存货金额', 'stock_amt', 'money', { sum: true, cost: true })],
    hint: '库存大于 0 且低于预警线（后端固定为 10，暂不可设）的商品 × 仓库，缺口 = 预警线 − 现有库存。',
    columns: () => [
      c('name', '商品名称', { width: 240, locked: 'left', card: 'title' }),
      c('sku', '商品编号', { width: 140, card: 'sub' }),
      c('warehouse', '仓库', { width: 110 }),
      c('unit', '单位', { width: 70 }),
      c('brand', '品牌', { width: 110 }),
      c('spec', '规格', { width: 110 }),
      qty('stock_qty', '现有库存', { card: 'sub' }),
      qty('warn_qty', '预警线'),
      qty('gap', '缺口'),
      money('stock_amt', '存货金额', { cost: true }),
    ],
  }),
  stock_warn_stats: base({
    key: 'stock_warn_stats',
    menuId: 'stock_warn_stats',
    title: '库存预警统计',
    group: '库存管理',
    listPath: '/stock/warning-stats',
    routeName: 'StockWarnStats',
    api: '/api/erp/low-stock',
    periodAware: false,
    limit: 2000,
    truncatable: true,
    params: ({ limit }) => ({ limit }),
    transform: (rows) => {
      const m = new Map();
      for (const r of rows) {
        const w = str(r.warehouse) || '默认仓';
        const g = m.get(w) || { warehouse: w, sku_count: 0, stock_qty: 0, min_qty: Infinity, stock_amt: 0 };
        g.sku_count += 1;
        g.stock_qty += num(r.stock_qty);
        g.min_qty = Math.min(g.min_qty, num(r.stock_qty));
        g.stock_amt += num(r.stock_amt);
        m.set(w, g);
      }
      return [...m.values()].map((g) => ({ ...g, min_qty: g.min_qty === Infinity ? 0 : g.min_qty })).sort((a, b) => b.sku_count - a.sku_count);
    },
    totals: [t('预警商品', 'sku_count', 'int', { sum: true }), t('预警库存合计', 'stock_qty', 'qty', { sum: true }), t('存货金额', 'stock_amt', 'money', { sum: true, cost: true })],
    hint: '把「库存预警」按仓库汇总：每个仓有多少个商品低于预警线（后端固定 10）。',
    columns: () => [
      c('warehouse', '仓库', { width: 200, locked: 'left', card: 'title' }),
      int('sku_count', '预警商品数', { card: 'sub' }),
      qty('stock_qty', '预警库存合计', { card: 'sub' }),
      qty('min_qty', '最低库存'),
      money('stock_amt', '存货金额', { cost: true }),
    ],
  }),
  negative_stock: base({
    key: 'negative_stock',
    menuId: 'negative_stock',
    title: '负库存查询',
    group: '库存管理',
    listPath: '/stock/negative',
    routeName: 'NegativeStock',
    api: '/api/erp/biz-report',
    periodAware: false,
    truncatable: true,
    params: ({ limit }) => ({ kind: 'negative_stock', limit }),
    totals: [t('商品数', 'sku_cnt', 'int'), t('负库存合计', 'qty', 'qty'), t('金额', 'cost_amt', 'money', { cost: true })],
    hint: '账面数量小于 0 的 仓库 × 商品；多因红冲 / 盘点 / 历史导入不一致，需盘点或调整对平。',
    columns: () => [
      c('name', '商品名称', { width: 240, locked: 'left', card: 'title' }),
      c('sku', '商品编号', { width: 140, card: 'sub' }),
      c('warehouse', '仓库', { width: 110 }),
      c('unit', '单位', { width: 70 }),
      c('brand', '品牌', { width: 110 }),
      c('spec', '规格', { width: 110 }),
      qty('qty', '负库存数量', { card: 'sub' }),
      money('unit_cost', '成本均价', { cost: true }),
      money('cost_amt', '库存金额', { cost: true }),
    ],
  }),
  zero_stock: base({
    key: 'zero_stock',
    menuId: 'zero_stock',
    title: '零库存查询',
    group: '库存管理',
    listPath: '/stock/zero',
    routeName: 'ZeroStock',
    api: '/api/erp/biz-report',
    periodAware: false,
    truncatable: true,
    params: ({ limit }) => ({ kind: 'zero_stock', limit }),
    totals: [t('商品数', 'sku_cnt', 'int')],
    hint: '未停用且各仓合计库存为 0 的商品；空库天数 = 距最近一次出入库的天数（没有业务记录的排在最后）。',
    columns: () => [
      c('name', '商品名称', { width: 240, locked: 'left', card: 'title' }),
      c('sku', '商品编号', { width: 140, card: 'sub' }),
      c('category', '分类', { width: 120 }),
      c('brand', '品牌', { width: 110 }),
      c('spec', '规格', { width: 110 }),
      c('unit', '单位', { width: 70 }),
      qty('qty', '账面库存'),
      c('last_biz_date', '最近业务日', { width: 120, type: 'date' }),
      int('idle_days', '空库天数', { card: 'sub' }),
    ],
  }),
});

export const reportKind = (k) => REPORT_KINDS[k] || REPORT_KINDS.sales_analysis;

/** 没有「成本查看」权限时去掉成本类列 / 合计项 */
export const visibleColumns = (kind, dim, canViewCost = true) => reportKind(kind).columns(dim).filter((x) => canViewCost || !x.cost);
export const visibleTotals = (kind, canViewCost = true) => reportKind(kind).totals.filter((x) => canViewCost || !x.cost);

export function defaultDim(kind) {
  const K = reportKind(kind);
  return K.dim ? K.dim.default : '';
}

/** 页面状态 → 接口 query；dim 缺省用配置默认；period 缺省本月 */
export function buildParams(kind, { period = '', dim = '' } = {}) {
  const K = reportKind(kind);
  return K.params({ period: period || DEFAULT_PERIOD, dim: dim || defaultDim(kind), limit: K.limit });
}

/** 后端行 → 前端行：只取列里声明的字段（from 取别名），数字类转数字，文本转字符串；行键用序号 */
export function normalizeReportRows(rows, kind, dim) {
  const K = reportKind(kind);
  const cols = K.columns(dim || defaultDim(kind));
  const list = objList(rows);
  return (K.transform ? K.transform(list) : list).map((raw, i) => {
    const r = asObj(raw);
    const out = { id: `r${i}` };
    for (const col of cols) {
      const v = r[col.from || col.prop];
      out[col.prop] = ['money', 'qty', 'int', 'pct'].includes(col.type) ? num(v) : str(v);
    }
    // 额外字段（行点击跳转要用）：原始 id 另存成 rawId，免得盖掉行键 id
    for (const p of K.extraProps) out[p === 'id' ? 'rawId' : p] = r[p];
    return out;
  });
}

/** 前端筛选标签：chipState = { [key]: value }，'' / 未选不过滤 */
export function applyChips(rows, kind, chipState = {}) {
  let list = rows || [];
  for (const chip of reportKind(kind).chips) {
    const v = chipState[chip.key];
    if (v) list = list.filter((r) => chip.test(r, v));
  }
  return list;
}

/** 单元格显示（纯函数，页面 formatter / CSV 共用口径）：money 两位小数、qty 最多 4 位、pct 带 %、date 取前 10 位 */
export function formatCell(type, v) {
  if (type === 'money') return num(v).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (type === 'qty') return num(v).toLocaleString('zh-CN', { maximumFractionDigits: 4 });
  if (type === 'int') return String(Math.round(num(v)));
  if (type === 'pct') return `${num(v).toFixed(2)}%`;
  if (type === 'date') return str(v).slice(0, 10);
  return str(v);
}

/** 关键字在所有文本列里模糊匹配（数字列不参与） */
export function filterReportRows(rows, kind, dim, q) {
  const props = reportKind(kind).columns(dim || defaultDim(kind)).filter((x) => x.type === 'text' || x.type === 'date').map((x) => x.prop);
  return (rows || []).filter((r) => matchKeyword(r, q, props));
}

/**
 * 合计栏：来源 = 接口返回的 totals / kpis（totalsFrom），没有就回落到对当前行求和（sum:true 的项总是求和）。
 * 返回 [{ label, type, value, text }]；毛利率这类比值不能求和，没有来源时不显示。
 */
export function reportTotals(kind, data, rows, canViewCost = true) {
  const K = reportKind(kind);
  const src = asObj(asObj(data)[K.totalsFrom]);
  const out = [];
  for (const item of visibleTotals(kind, canViewCost)) {
    let v;
    if (item.count) v = (rows || []).length;
    else if (item.sum) v = (rows || []).reduce((s, r) => s + num(r[item.from]), 0);
    else if (src[item.from] != null) v = num(src[item.from]);
    else if (item.type !== 'pct' && (rows || []).some((r) => r[item.from] != null)) v = (rows || []).reduce((s, r) => s + num(r[item.from]), 0);
    else continue;
    out.push({ label: item.label, type: item.type, value: Math.round(v * 10000) / 10000, text: formatCell(item.type, v) });
  }
  return out;
}

/** 明细类报表被 limit 截断时提示 */
export const isTruncated = (kind, rows) => {
  const K = reportKind(kind);
  return (K.truncatable || ['sales_detail', 'purchase_detail'].includes(K.key)) && (rows || []).length >= K.limit;
};
