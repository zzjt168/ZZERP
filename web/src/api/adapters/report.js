// 报表类页面（销售 / 进货 / 库存汇总、明细、利润）：配置 + 纯函数适配层（无依赖，可 node --test）。
// 一份配置 REPORT_KINDS 同时决定：接口与参数、维度切换、列、合计栏、导出；新增一种报表只加一项配置。
// 后端：`/api/erp/analysis`、`/api/erp/sales-report`、`/api/erp/purchase-report`、`/api/erp/profit-analysis`、`/api/erp/warehouse-summary`
// 都只认已过账单据（basis=confirmed_only），期间只有命名区间（今天 / 本周 / 本月 …），没有自定义日期。
import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';
import { matchKeyword } from '../../utils/tableSort.js';
import { DOC_KINDS } from './saleOrder.js';
import { DOC_SHORT } from './docRead.js';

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
  // 勾选后的批量写操作（见 price_track）：{ key, label, perm, confirm(n), api, body(rows, dim), done(j, n) }
  batch: null,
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
  // 进货走势（/api/erp/purchase-report?kind=daily）：按日 / 周 / 月 / 季 / 年汇总已过账进货与进退
  purchase_trend: base({
    key: 'purchase_trend',
    menuId: 'r_purchase_trend',
    title: '进货走势',
    group: '进货管理',
    listPath: '/reports/purchase-trend',
    routeName: 'ReportPurchaseTrend',
    api: '/api/erp/purchase-report',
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
    totals: [t('实际进货金额', 'purchase_amt'), t('进货金额', 'in_amt'), t('进退金额', 'ret_amt'), t('实际进货数量', 'purchase_qty', 'qty')],
    hint: '实际进货 = 进货单 − 进货退货，只含已过账单据；按日 / 周 / 月 / 季 / 年切换粒度。',
    columns: () => [
      c('day', '时间', { width: 130, locked: 'left', card: 'title' }),
      int('in_cnt', '进货单'),
      int('ret_cnt', '进退单'),
      qty('in_qty', '进货数量'),
      qty('ret_qty', '进退数量'),
      qty('purchase_qty', '实际进货数量', { card: 'sub' }),
      money('in_amt', '进货金额'),
      money('ret_amt', '进退金额'),
      money('purchase_amt', '实际进货金额', { card: 'sub' }),
      money('ap', '应付'),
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


// ===== 第七批：biz-report 通用报表（行是 {字段: 值}，列标题在配置里；没有日期参数，口径见各自 hint）=====
const bizKind = (o) => base({ api: '/api/erp/biz-report', periodAware: false, truncatable: true, params: ({ limit }) => ({ kind: o.biz, limit }), ...o });
const rankCol = () => int('rank', '排名', { width: 70, align: 'center' });
const skuCols = (extra = []) => [c('name', '商品名称', { width: 220, card: 'title' }), c('sku', '商品编号', { width: 140, card: 'sub' }), ...extra];
const retRankCols = () => [
  rankCol(),
  ...skuCols([c('brand', '品牌', { width: 110 }), c('unit', '单位', { width: 70 })]),
  int('bill_cnt', '退货笔数'),
  qty('qty', '退货数量', { card: 'sub' }),
  money('amt', '退货金额', { card: 'sub' }),
  c('last_date', '最近退货日', { width: 116, type: 'date' }),
];

Object.assign(REPORT_KINDS, {
  gross_rank: bizKind({
    key: 'gross_rank', menuId: 'r_gross_rank', biz: 'r_gross_rank', title: '毛利排行报表', group: '销售管理', listPath: '/reports/gross-rank', routeName: 'ReportGrossRank',
    totals: [t('商品数', 'sku_cnt', 'int', { count: true }), t('净销售额', 'amt', 'money', { sum: true }), t('毛利', 'gross', 'money', { sum: true, cost: true })],
    hint: '按商品的净销售（销售单 − 销售退货）毛利排行；成本 / 毛利受「成本查看」权限控制。',
    columns: () => [
      rankCol(),
      ...skuCols([c('brand', '品牌', { width: 110 }), c('unit', '单位', { width: 70 })]),
      int('bill_cnt', '销售笔数'),
      qty('qty', '净销售数量'),
      money('amt', '净销售额', { card: 'sub' }),
      money('cost_amt', '成本', { cost: true }),
      money('gross', '毛利', { cost: true, card: 'sub' }),
      pct('gross_rate', '毛利率', { cost: true }),
    ],
  }),
  customer_rank: bizKind({
    key: 'customer_rank', menuId: 'r_customer_rank', biz: 'r_customer_rank', title: '客户排行报表', group: '销售管理', listPath: '/reports/customer-rank', routeName: 'ReportCustomerRank',
    totals: [t('客户数', 'name', 'int', { count: true }), t('净销售金额', 'amt', 'money', { sum: true })],
    hint: '按客户的净销售金额排行（销售单 − 销售退货）。',
    columns: () => [rankCol(), c('name', '客户', { width: 240, card: 'title' }), int('bill_cnt', '销售笔数'), qty('qty', '净销售数量'), money('amt', '净销售金额', { card: 'sub' }), c('last_date', '最近成交日', { width: 116, type: 'date', card: 'sub' })],
  }),
  purchase_rank: bizKind({
    key: 'purchase_rank', menuId: 'r_purchase_rank', biz: 'r_purchase_rank', title: '进货排行报表', group: '进货管理', listPath: '/reports/purchase-rank', routeName: 'ReportPurchaseRank',
    totals: [t('商品数', 'sku', 'int', { count: true }), t('净进货金额', 'amt', 'money', { sum: true })],
    hint: '按商品的净进货金额排行（进货单 − 进货退货）。',
    columns: () => [rankCol(), ...skuCols([c('brand', '品牌', { width: 110 }), c('spec', '规格', { width: 110 }), c('unit', '单位', { width: 70 })]), int('bill_cnt', '进货笔数'), qty('qty', '净进货数量'), money('amt', '净进货金额', { card: 'sub' })],
  }),
  supplier_rank: bizKind({
    key: 'supplier_rank', menuId: 'r_supplier_rank', biz: 'r_supplier_rank', title: '供应商排行报表', group: '进货管理', listPath: '/reports/supplier-rank', routeName: 'ReportSupplierRank',
    totals: [t('供应商数', 'name', 'int', { count: true }), t('净进货金额', 'amt', 'money', { sum: true })],
    hint: '按供应商的净进货金额排行（进货单 − 进货退货）。',
    columns: () => [rankCol(), c('name', '供应商', { width: 240, card: 'title' }), int('bill_cnt', '进货笔数'), qty('qty', '净进货数量'), money('amt', '净进货金额', { card: 'sub' }), c('last_date', '最近进货日', { width: 116, type: 'date', card: 'sub' })],
  }),
  return_rank: bizKind({
    key: 'return_rank', menuId: 'r_return_rank', biz: 'r_return_rank', title: '销售退货排行', group: '销售管理', listPath: '/reports/return-rank', routeName: 'ReportReturnRank',
    totals: [t('商品数', 'sku', 'int', { count: true }), t('退货金额', 'amt', 'money', { sum: true })],
    hint: '按商品的销售退货金额排行。',
    columns: retRankCols,
  }),
  purchase_return_rank: bizKind({
    key: 'purchase_return_rank', menuId: 'r_purchase_return_rank', biz: 'r_purchase_return_rank', title: '进货退货排行', group: '进货管理', listPath: '/reports/purchase-return-rank', routeName: 'ReportPurchaseReturnRank',
    totals: [t('商品数', 'sku', 'int', { count: true }), t('退货金额', 'amt', 'money', { sum: true })],
    hint: '按商品的进货退货金额排行。',
    columns: retRankCols,
  }),
  psi: bizKind({
    key: 'psi', menuId: 'r_psi', biz: 'r_psi', title: '进销存综合分析', group: '报表中心', listPath: '/reports/psi', routeName: 'ReportPsi',
    totals: [t('入库合计', 'in_qty', 'qty', { sum: true }), t('出库合计', 'out_qty', 'qty', { sum: true }), t('期末数量', 'end_qty', 'qty', { sum: true }), t('期末金额', 'end_amt', 'money', { sum: true, cost: true })],
    hint: '本期 = 本自然月已过账；期初 ≈ 期末 − 入库 + 出库（近似，含调整 / 盘点）。',
    columns: () => [...skuCols([c('warehouse', '仓库', { width: 110 })]), qty('open_qty', '期初数量'), qty('in_qty', '本期入库'), qty('out_qty', '本期出库'), qty('end_qty', '期末数量', { card: 'sub' }), money('end_amt', '期末金额', { cost: true })],
  }),
  tier: bizKind({
    key: 'tier', menuId: 'r_tier', biz: 'r_tier', title: '客户分层管理', group: '报表中心', listPath: '/reports/tier', routeName: 'ReportTier',
    chips: [{ key: 'kind', label: '内容', options: [{ value: 'sum', label: '分层合计' }, { value: 'detail', label: '客户明细' }], test: (r, v) => (v === 'sum') === (r.name === '（分层合计）') }],
    totals: [t('行数', 'name', 'int', { count: true }), t('应收余额', 'balance', 'money', { sum: true })],
    hint: '按客户累计应收绝对值分层（高额 ≥ 1 万 / 中额 1 千 ~ 1 万 / 小额 < 1 千），「分层合计」行是各层客户数，其余是有余额的客户明细。',
    columns: () => [c('tier', '分层', { width: 160, locked: 'left', card: 'sub' }), c('name', '客户', { width: 240, card: 'title' }), int('count', '户数', { nullable: true }), money('balance', '应收余额', { nullable: true, card: 'sub' }), c('contact', '联系人', { width: 110 }), c('phone', '电话', { width: 130 })],
  }),
  op_daily: bizKind({
    key: 'op_daily', menuId: 'r_op_daily', biz: 'r_op_daily', title: '操作员日报', group: '报表中心', listPath: '/reports/op-daily', routeName: 'ReportOpDaily',
    transform: (rows) => rows.map((r) => ({ ...r, doc_type: DOC_SHORT[str(r.doc_type)] || str(r.doc_type) })),
    totals: [t('草稿', 'draft_n', 'int', { sum: true }), t('已过账', 'conf_n', 'int', { sum: true }), t('作废', 'void_n', 'int', { sum: true }), t('金额', 'amt', 'money', { sum: true })],
    hint: '按今日业务日期汇总，每个操作员 × 单据类型一行；含草稿 / 已过账 / 作废分列。',
    columns: () => [c('person', '操作员', { width: 120, locked: 'left', card: 'title' }), c('doc_type', '单据类型', { width: 130, card: 'sub' }), int('draft_n', '草稿'), int('conf_n', '已过账'), int('void_n', '作废'), int('cnt', '合计笔数'), qty('qty', '数量'), money('amt', '金额', { card: 'sub' })],
  }),
  sales_perf: bizKind({
    key: 'sales_perf', menuId: 'r_sales_perf', biz: 'r_sales_perf', title: '业务员业绩分析', group: '销售管理', listPath: '/reports/sales-perf', routeName: 'ReportSalesPerf',
    totals: [t('业务员', 'person', 'int', { count: true }), t('销售金额', 'amt', 'money', { sum: true }), t('销售毛利', 'gross', 'money', { sum: true, cost: true })],
    hint: '按业务员汇总已过账销售（出库 − 退货），成本 / 毛利受「成本查看」权限控制。',
    columns: () => [c('person', '业务员', { width: 140, locked: 'left', card: 'title' }), int('bill_cnt', '销售笔数'), qty('qty', '实际销售数量'), money('amt', '实际销售金额', { card: 'sub' }), money('cost_amt', '销售成本', { cost: true }), money('gross', '销售毛利', { cost: true, card: 'sub' }), money('discount_amt', '优惠 / 费用')],
  }),
  repurchase: bizKind({
    key: 'repurchase', menuId: 'r_repurchase', biz: 'r_repurchase', title: '复购率统计', group: '销售管理', listPath: '/reports/repurchase', routeName: 'ReportRepurchase',
    chips: [{ key: 'flag', label: '复购', options: [{ value: '异常', label: '异常' }, { value: '正常', label: '正常' }], test: (r, v) => r.exception_flag === v }],
    totals: [t('客户数', 'name', 'int', { count: true }), t('成交金额', 'amt', 'money', { sum: true })],
    hint: '复购率 ≈ (成交单数 − 1) / 成交单数；复购异常 = 超过设定天数未成交（基础设置·客户复购异常天数）。仅统计销售出库（不含作废）。',
    columns: () => [c('name', '客户', { width: 220, locked: 'left', card: 'title' }), int('bill_cnt', '成交单数'), money('amt', '成交金额', { card: 'sub' }), c('first_date', '首次成交', { width: 116, type: 'date' }), c('last_date', '最近成交', { width: 116, type: 'date' }), int('span_days', '间隔天数'), int('idle_days', '未成交天数', { card: 'sub' }), pct('repurchase_rate', '复购率'), c('exception_flag', '复购异常', { width: 100 })],
  }),
  dist_analysis: bizKind({
    key: 'dist_analysis', menuId: 'r_dist_analysis', biz: 'r_dist_analysis', title: '铺货分析', group: '销售管理', listPath: '/reports/dist-analysis', routeName: 'ReportDistAnalysis',
    totals: [t('商品数', 'sku', 'int', { count: true }), t('库存数量', 'stock_qty', 'qty', { sum: true }), t('近 90 天销售额', 'sell_amt_90d', 'money', { sum: true })],
    hint: '每个商品铺在几个仓库、近 90 天卖给了几个客户、卖了多少。',
    columns: () => [...skuCols(), int('wh_cnt', '铺货仓库数'), qty('stock_qty', '库存数量'), int('partner_cnt', '近 90 天客户数'), qty('sell_qty_90d', '近 90 天销量'), money('sell_amt_90d', '近 90 天销售额', { card: 'sub' })],
  }),
  stock_dist: bizKind({
    key: 'stock_dist', menuId: 'stock_dist', biz: 'stock_dist', title: '库存分布表', group: '库存管理', listPath: '/stock/dist', routeName: 'StockDist',
    totals: [t('行数', 'row_cnt', 'int'), t('多仓商品', 'multi_wh_sku', 'int'), t('库存数量', 'qty', 'qty'), t('库存金额', 'cost_amt', 'money', { cost: true })],
    hint: '每个商品在各仓库的库存分布；「占用仓数」> 1 表示分散在多个仓。',
    columns: () => [...skuCols([c('brand', '品牌', { width: 110 })]), c('warehouse', '仓库', { width: 110 }), c('unit', '单位', { width: 70 }), qty('qty', '本仓库存', { card: 'sub' }), money('unit_cost', '成本均价', { cost: true }), money('cost_amt', '库存金额', { cost: true }), int('wh_cnt', '占用仓数'), qty('total_qty', '全仓合计')],
  }),
  turnover: bizKind({
    key: 'turnover', menuId: 'turnover', biz: 'turnover', title: '库存周转率报表', group: '库存管理', listPath: '/stock/turnover', routeName: 'StockTurnover',
    totals: [t('商品数', 'sku', 'int', { count: true }), t('实际库存', 'stock_qty', 'qty', { sum: true }), t('90 天出库量', 'out_90d', 'qty', { sum: true })],
    hint: '周转次数 = 近 90 天出库量 / 现库存；周转天数 = 90 / 周转次数（没有出库的商品周转天数为 0）。',
    columns: () => [...skuCols(), qty('stock_qty', '实际库存'), qty('out_90d', '90 天出库量'), qty('turns', '周转次数', { card: 'sub' }), qty('turn_days', '周转天数', { card: 'sub' })],
  }),
  stock_aging: bizKind({
    key: 'stock_aging', menuId: 'stock_aging', biz: 'stock_aging', title: '库存库龄分析', group: '库存管理', listPath: '/stock/aging', routeName: 'StockAging',
    chips: [{ key: 'bucket', label: '库龄', options: ['0-30天', '31-60天', '61-90天', '91-180天', '180天以上', '未追踪'].map((v) => ({ value: v, label: v })), test: (r, v) => r.age_bucket === v }],
    totals: [t('行数', 'sku', 'int', { count: true }), t('库存数量', 'stock_qty', 'qty', { sum: true }), t('库存金额', 'stock_amt', 'money', { sum: true, cost: true })],
    hint: '库龄 = 距该商品在该仓最近一次业务的天数；没有业务记录的归「未追踪」。',
    columns: () => [...skuCols([c('warehouse', '仓库', { width: 110 })]), qty('stock_qty', '库存数量'), money('stock_amt', '库存金额', { cost: true }), c('last_biz_date', '最近业务日期', { width: 120, type: 'date' }), int('age_days', '库龄（天）', { nullable: true, card: 'sub' }), c('age_bucket', '库龄分段', { width: 110, card: 'sub' })],
  }),
  stock_abc: bizKind({
    key: 'stock_abc', menuId: 'stock_abc', biz: 'stock_abc', title: '库存ABC分析', group: '库存管理', listPath: '/stock/abc', routeName: 'StockAbc',
    chips: [{ key: 'abc', label: '等级', options: ['A', 'B', 'C'].map((v) => ({ value: v, label: v })), test: (r, v) => r.abc === v }],
    totals: [t('商品数', 'sku_cnt', 'int'), t('库存金额', 'cost_amt', 'money', { cost: true }), t('A 类', 'a', 'int'), t('B 类', 'b', 'int'), t('C 类', 'c', 'int')],
    hint: '按库存成本金额降序，累计占比 ≤ 70% 为 A，70% ~ 90% 为 B，其余为 C（帕累托）。库存金额受「成本查看」权限控制。',
    columns: () => [...skuCols(), qty('qty', '库存数量'), money('cost_amt', '库存成本', { cost: true }), pct('share_pct', '占比', { cost: true }), pct('cum_pct', '累计占比', { cost: true }), c('abc', 'ABC', { width: 80, align: 'center', card: 'sub' })],
  }),
  slow_moving: bizKind({
    key: 'slow_moving', menuId: 'slow_moving', biz: 'slow_moving', title: '滞销 / 未销售分析', group: '库存管理', listPath: '/stock/slow-moving', routeName: 'SlowMoving',
    totals: [t('商品数', 'sku', 'int', { count: true }), t('库存数量', 'stock_qty', 'qty', { sum: true }), t('库存金额', 'stock_amt', 'money', { sum: true, cost: true })],
    hint: '未销售天数 = 距最近一次销售的天数，从未销售的显示为空；越久没卖、库存越多的越靠前（可点表头排序）。',
    columns: () => [...skuCols(), c('last_sell_date', '最近销售日期', { width: 120, type: 'date' }), int('days_unsold', '未销售天数', { nullable: true, card: 'sub' }), qty('stock_qty', '库存数量'), money('stock_amt', '库存金额', { cost: true, card: 'sub' }), int('bill_cnt', '销售笔数'), qty('sell_qty', '销售数量'), money('sell_amt', '销售金额'), int('ret_cnt', '退货笔数'), qty('ret_qty', '退货数量'), money('ret_amt', '退货金额'), qty('qty_total', '合计数量'), money('net_amt', '合计金额'), money('profit', '利润', { cost: true })],
  }),
  doc_stats: base({
    key: 'doc_stats', menuId: 'doc_stats', title: '单据综合统计', group: '报表中心', listPath: '/reports/doc-stats', routeName: 'ReportDocStats',
    api: '/api/erp/doc-stats', periodAware: false, params: () => ({}),
    totals: [t('草稿', 'draft_n', 'int', { sum: true }), t('已过账', 'conf_n', 'int', { sum: true }), t('作废', 'void_n', 'int', { sum: true }), t('过账金额', 'conf_amt', 'money', { sum: true })],
    hint: '各类单据的草稿 / 已过账 / 作废张数和金额一览。',
    columns: () => [c('label', '单据', { width: 200, locked: 'left', card: 'title' }), int('draft_n', '草稿'), int('conf_n', '已过账', { card: 'sub' }), int('void_n', '作废'), money('draft_amt', '草稿金额'), qty('conf_qty', '过账数量'), money('conf_amt', '过账金额', { card: 'sub' }), c('last_date', '最近过账日', { width: 116, type: 'date' })],
  }),
  price_track: base({
    key: 'price_track', menuId: 'r_price_track', title: '价格跟踪报表', group: '报表中心', listPath: '/reports/price-track', routeName: 'ReportPriceTrack',
    api: '/api/erp/price-track', periodAware: false, limit: 2000, truncatable: true,
    paged: { maxPages: 10 },
    // 维度：进货价 / 销售价 / 已隐藏（进货 / 销售）——已隐藏里可以「恢复所选」
    dim: {
      param: 'side',
      label: '价格',
      options: [
        { value: 'buy', label: '进货价' },
        { value: 'sell', label: '销售价' },
        { value: 'buy_hidden', label: '已隐藏·进货' },
        { value: 'sell_hidden', label: '已隐藏·销售' },
      ],
      default: 'buy',
    },
    params: ({ dim, page }) => ({ side: String(dim).startsWith('sell') ? 'sell' : 'buy', page: page || 1, page_size: 200, ...(String(dim).endsWith('_hidden') ? { hidden: 1 } : {}) }),
    extraProps: ['doc_id', 'side', 'hide_key'],
    // 批量「隐藏」：只写一个本机设置键（隐藏集合），不动任何单据；「已隐藏」维度下改为「恢复所选」
    batchByDim: (dim) => (String(dim).endsWith('_hidden') ? REPORT_KINDS.price_track.restore : REPORT_KINDS.price_track.batch),
    restore: {
      key: 'restore',
      label: '恢复所选',
      perm: 'erp.reports.view',
      confirm: (n) => `确认恢复选中的 ${n} 条？恢复后会重新出现在「进货价 / 销售价」列表里。`,
      api: '/api/erp/price-track/hide',
      body: (rows, dim) => ({
        side: String(dim).startsWith('sell') ? 'sell' : 'buy',
        keys: rows.map((r) => ({ hide_key: r.hide_key, partner: r.partner, sku: r.sku, product_name: r.product_name })),
        hide: false,
      }),
      done: (j, n) => `已恢复 ${Number(j && j.changed) || n} 条`,
    },
    batch: {
      key: 'hide',
      label: '隐藏所选',
      perm: 'erp.reports.view',
      confirm: (n) => `确认从跟踪列表隐藏选中的 ${n} 条？\n只是不再显示，不会删除进销存单据。`,
      api: '/api/erp/price-track/hide',
      body: (rows, dim) => ({
        side: String(dim).startsWith('sell') ? 'sell' : 'buy',
        keys: rows.map((r) => ({ hide_key: r.hide_key, partner: r.partner, sku: r.sku, product_name: r.product_name })),
        hide: true,
      }),
      done: (j, n) => `已隐藏 ${Number(j && j.changed) || n} 条`,
    },
    rowPath: (r) => (r.doc_id ? `${(r.side === 'sell' ? DOC_KINDS.outbound : DOC_KINDS.inbound).listPath}/${r.doc_id}` : ''),
    totals: [t('往来 × 商品', 'sku', 'int', { count: true })],
    hint: '每个往来单位 × 商品最近一笔已过账单价；点行打开那一笔单据；勾选后可「隐藏所选」（不删单据），隐藏的在「已隐藏」里可以恢复。',
    columns: (dim) => [
      c('partner', String(dim).startsWith('sell') ? '客户名称' : '供应商名称', { width: 200, locked: 'left', card: 'sub' }),
      c('product_name', '品名', { width: 220, card: 'title' }),
      c('sku', '商品编号', { width: 140 }),
      c('brand', '品牌', { width: 100 }),
      c('spec', '规格', { width: 100 }),
      c('model', '型号', { width: 100 }),
      c('batch', '批次', { width: 140 }),
      c('last_price', '最近单价', { type: 'price', width: 110, align: 'right', card: 'sub' }),
      c('last_date', String(dim).startsWith('sell') ? '最近销售时间' : '最近进货时间', { width: 130, type: 'date' }),
      c('last_doc_no', '单据编号', { width: 170 }),
    ],
  }),
});

// ===== 第八批：单据统计（flow-stats）/ 财务统计 / 三大财务报表 / 商品·客户销售分析别名 =====
const FLOW_DIMS = [
  { value: 'product', label: '按商品' },
  { value: 'warehouse', label: '按仓库' },
  { value: 'day', label: '按日期' },
];
const flowCols = (dim) => [
  dim === 'product'
    ? c('dim_name', '商品名称', { width: 240, locked: 'left', card: 'title' })
    : dim === 'warehouse'
      ? c('dim_key', '仓库', { width: 160, locked: 'left', card: 'title' })
      : c('dim_key', '业务日期', { width: 130, type: 'date', locked: 'left', card: 'title' }),
  ...(dim === 'product' ? [c('dim_key', '商品编号', { width: 150, card: 'sub' })] : []),
  int('bill_cnt', '笔数'),
  qty('qty', '数量', { card: 'sub' }),
  money('amt', '金额', { card: 'sub' }),
  money('cost_amt', '成本', { cost: true }),
];
const flowKind = (key, menuId, title, group, listPath, routeName, type, tag = '') =>
  base({
    key, menuId, title, group, listPath, routeName,
    api: '/api/erp/flow-stats',
    dim: { param: 'dim', label: '维度', options: FLOW_DIMS, default: 'product' },
    truncatable: true,
    params: ({ period, dim, limit }) => ({ type, dim, period, limit, ...(tag ? { tag } : {}) }),
    totals: [t('笔数', 'bill_cnt', 'int'), t('数量', 'qty', 'qty'), t('金额', 'amt', 'money'), t('成本', 'cost_amt', 'money', { cost: true })],
    hint: `${title.replace('统计', '')}按商品 / 仓库 / 日期汇总（只含已过账单据）。`,
    columns: flowCols,
  });
const rateCols = (keyLabel, keyProp, dateLabel) => [rankCol(), c(keyProp, keyLabel, { width: 240, card: 'title' }), int('bill_cnt', `${dateLabel}笔数`), money('amt', `${dateLabel}金额`, { card: 'sub' }), c('last_date', `最近${dateLabel}日`, { width: 116, type: 'date', card: 'sub' })];

const asSalesClone = (src, o) => ({ ...REPORT_KINDS[src], ...o, dim: { ...REPORT_KINDS[src].dim, default: o.dimDefault } });

Object.assign(REPORT_KINDS, {
  inbound_stats: flowKind('inbound_stats', 'r_inbound_stats', '进货单统计', '进货管理', '/reports/inbound-stats', 'ReportInboundStats', 'inbound'),
  outbound_stats: flowKind('outbound_stats', 'r_outbound_stats', '销售单统计', '销售管理', '/reports/outbound-stats', 'ReportOutboundStats', 'outbound'),
  transfer_stats: flowKind('transfer_stats', 'r_transfer', '移仓单统计', '库存管理', '/reports/transfer-stats', 'ReportTransferStats', 'stock_transfer'),
  other_in_stats: flowKind('other_in_stats', 'r_other_in_stats', '其他入库单统计', '库存管理', '/reports/other-in-stats', 'ReportOtherInStats', 'other_in'),
  other_out_stats: flowKind('other_out_stats', 'r_other_out_stats', '其他出库单统计', '库存管理', '/reports/other-out-stats', 'ReportOtherOutStats', 'other_out'),
  asm_stats: flowKind('asm_stats', 'asm_stats', '拆装单统计', '库存管理', '/reports/asm-stats', 'ReportAsmStats', 'stock_adjust', '[拆装]'),
  product_sales_analysis: asSalesClone('sales_analysis', { key: 'product_sales_analysis', menuId: 'product_sales_analysis', title: '商品销售分析', listPath: '/reports/product-sales', routeName: 'ReportProductSales', dimDefault: 'product' }),
  customer_sales_analysis: asSalesClone('sales_analysis', { key: 'customer_sales_analysis', menuId: 'customer_sales_analysis', title: '客户销售分析', listPath: '/reports/customer-sales', routeName: 'ReportCustomerSales', dimDefault: 'partner' }),

  receipt_stats: bizKind({
    key: 'receipt_stats', menuId: 'r_receipt_stats', biz: 'r_receipt_stats', title: '收款统计', group: '财务管理', listPath: '/reports/receipt-stats', routeName: 'ReportReceiptStats',
    totals: [t('收款笔数', 'cnt', 'int'), t('收款金额', 'amt', 'money')],
    hint: '按客户汇总已过账收款单（笔数 / 金额 / 最近收款日）。',
    columns: () => rateCols('客户', 'name', '收款'),
  }),
  payment_stats: bizKind({
    key: 'payment_stats', menuId: 'r_payment_stats', biz: 'r_payment_stats', title: '付款统计', group: '财务管理', listPath: '/reports/payment-stats', routeName: 'ReportPaymentStats',
    totals: [t('付款笔数', 'cnt', 'int'), t('付款金额', 'amt', 'money')],
    hint: '按供应商汇总已过账付款单（笔数 / 金额 / 最近付款日）。',
    columns: () => rateCols('供应商', 'name', '付款'),
  }),
  expense_report: bizKind({
    key: 'expense_report', menuId: 'r_expense', biz: 'r_expense', title: '费用报表', group: '财务管理', listPath: '/reports/expense', routeName: 'ReportExpense',
    chips: [{ key: 'section', label: '分段', options: [{ value: '按月', label: '按月' }, { value: '按科目/摘要', label: '按科目 / 摘要' }], test: (r, v) => r.section === v }],
    totals: [t('行数', 'section', 'int', { count: true }), t('金额', 'amt', 'money', { sum: true })],
    hint: '其他费用单汇总：「按月」一段、「按科目 / 摘要」（按往来 / 摘要，近似费用科目）一段。注意两段金额各自是全部费用，不能相加，合计栏仅供参考。',
    columns: () => [c('section', '分段', { width: 120, card: 'sub' }), c('ym', '月份', { width: 100, card: 'title' }), c('subject', '科目 / 摘要', { width: 220 }), int('cnt', '笔数'), money('amt', '金额', { card: 'sub' }), c('last_date', '最近日期', { width: 116, type: 'date' })],
  }),
  income_report: bizKind({
    key: 'income_report', menuId: 'r_income', biz: 'r_income', title: '收入报表', group: '财务管理', listPath: '/reports/income', routeName: 'ReportIncome',
    totals: [t('收款笔数', 'cnt', 'int', { sum: true }), t('收款金额', 'amt', 'money', { sum: true })],
    hint: '按月汇总已过账收款（笔数 / 金额 / 涉及客户数 / 业务员数）。',
    columns: () => [c('ym', '月份', { width: 110, locked: 'left', card: 'title' }), int('cnt', '收款笔数'), qty('qty', '单据数量'), money('amt', '收款金额', { card: 'sub' }), int('partner_cnt', '客户数'), int('sp_cnt', '业务员数')],
  }),
  gift_report: bizKind({
    key: 'gift_report', menuId: 'r_gift', biz: 'r_gift', title: '赠品报表', group: '报表中心', listPath: '/reports/gift', routeName: 'ReportGift',
    totals: [t('行数', 'sku', 'int', { count: true }), t('数量', 'qty', 'qty', { sum: true }), t('成本金额', 'cost_amt', 'money', { sum: true, cost: true })],
    hint: '已过账销售单中单价为 0、或备注含「赠」的明细行（含辅材赠送）。',
    columns: () => [c('doc_date', '业务日期', { width: 116, type: 'date' }), c('doc_no', '销售单号', { width: 170, card: 'title' }), c('partner', '客户', { width: 180, card: 'sub' }), c('sku', '货号', { width: 140 }), c('name', '品名', { width: 200 }), qty('qty', '数量'), money('cost_amt', '成本金额', { cost: true }), c('note', '备注', { width: 160 }), c('salesperson', '业务员', { width: 100 })],
  }),
  share_history: bizKind({
    key: 'share_history', menuId: 'r_share_hist', biz: 'r_share_hist', title: '分享历史', group: '报表中心', listPath: '/reports/share-history', routeName: 'ReportShareHistory',
    totals: [t('分享次数', 'doc_no', 'int', { count: true })],
    hint: '单据分享（链接 / 微信等）的记录。',
    columns: () => [c('shared_at', '分享时间', { width: 160 }), c('type_label', '单据类型', { width: 140 }), c('doc_no', '单据编号', { width: 170, card: 'title' }), c('partner_name', '往来单位', { width: 180, card: 'sub' }), c('shared_by', '分享人', { width: 100 }), c('channel', '渠道', { width: 100 }), c('doc_date', '业务日期', { width: 116, type: 'date' })],
  }),
  cost_report: bizKind({
    key: 'cost_report', menuId: 'cost_report', biz: 'cost_report', title: '成本重算报告', group: '库存管理', listPath: '/stock/cost-report', routeName: 'StockCostReport',
    totals: [t('商品数', 'sku_cnt', 'int'), t('库存数量', 'qty', 'qty'), t('库存成本', 'cost_amt', 'money', { cost: true })],
    hint: '各仓库当前的库存数量 / 成本均价 / 库存成本，成本受「成本查看」权限控制（只读，重算本身仍在旧版）。',
    columns: () => [...skuCols([c('warehouse', '仓库', { width: 110 }), c('unit', '单位', { width: 70 })]), qty('qty', '库存数量'), money('unit_cost', '成本均价', { cost: true }), money('cost_amt', '库存成本', { cost: true, card: 'sub' })],
  }),
  partner_stats: base({
    key: 'partner_stats', menuId: 'r_partner_stats', title: '往来统计', group: '财务管理', listPath: '/reports/partner-stats', routeName: 'ReportPartnerStats',
    api: '/api/erp/partner-balances', periodAware: false,
    dim: { param: 'kind', label: '往来', options: [{ value: 'customer', label: '客户应收' }, { value: 'supplier', label: '供应商应付' }], default: 'customer' },
    params: ({ dim }) => ({ kind: dim === 'supplier' ? 'supplier' : 'customer' }),
    totals: [t('往来单位', 'name', 'int', { count: true }), t('余额', 'balance', 'money', { sum: true })],
    hint: '客户应收 ≈ 期初应收 + 销售单 − 销售退货 − 收款；供应商应付 ≈ 期初应付 + 进货单 − 进货退货 − 付款（只含已过账）。',
    columns: (dim) => [c('name', dim === 'supplier' ? '供应商' : '客户', { width: 240, locked: 'left', card: 'title' }), c('contact', '联系人', { width: 110 }), c('phone', '电话', { width: 130 }), money('debit', dim === 'supplier' ? '应付增加' : '应收增加'), money('credit', dim === 'supplier' ? '付款及退货' : '收款及退货'), money('balance', dim === 'supplier' ? '应付余额' : '应收余额', { card: 'sub' })],
  }),
  customer_analysis: base({
    key: 'customer_analysis', menuId: 'r_customer_analysis', title: '客户分析报表', group: '报表中心', listPath: '/reports/customer-analysis', routeName: 'ReportCustomerAnalysis',
    api: '/api/erp/customer-analysis', truncatable: true,
    params: ({ period, limit }) => ({ period, limit }),
    totals: [t('客户数', 'name', 'int', { count: true }), t('本期交易金额', 'curr_amt', 'money', { sum: true }), t('累计应收', 'ar_balance', 'money', { sum: true })],
    hint: '本期交易金额与上期（环比）、去年同期（同比）对比；未交易天数 = 距最近一次交易的天数。',
    columns: () => [c('name', '客户名称', { width: 220, locked: 'left', card: 'title' }), int('trade_count', '交易次数'), int('sku_count', '拿货SKU数'), c('first_trade', '首次交易', { width: 116, type: 'date' }), c('last_trade', '最近交易', { width: 116, type: 'date' }), int('idle_days', '未交易天数'), money('curr_amt', '本期交易金额', { card: 'sub' }), money('prev_amt', '上期交易金额'), money('yoy_amt', '去年同期交易金额'), money('ar_balance', '累计应收', { card: 'sub' }), pct('mom_pct', '环比', { nullable: true }), pct('yoy_pct', '同比', { nullable: true })],
  }),
  finance_pl: base({
    key: 'finance_pl', menuId: 'r_pl', title: '利润表', group: '财务管理', listPath: '/reports/finance-pl', routeName: 'ReportFinancePl',
    api: '/api/erp/finance-statements', params: ({ period }) => ({ kind: 'pl', period }),
    rowsFrom: (j) => [
      ...objList(asObj(j).rows).map((r) => ({ ...r, kind: '汇总' })),
      ...objList(asObj(j).income_items).map((r) => ({ item_name: `收入构成 · ${str(r.label)}`, curr_add: r.amt, pct: r.pct, kind: '收入构成' })),
      ...objList(asObj(j).expense_items).map((r) => ({ item_name: `支出构成 · ${str(r.label)}`, curr_add: r.amt, pct: r.pct, kind: '支出构成' })),
    ],
    chips: [{ key: 'kind', label: '内容', options: [{ value: '汇总', label: '汇总' }, { value: '收入构成', label: '收入构成' }, { value: '支出构成', label: '支出构成' }], test: (r, v) => r.kind === v }],
    totalsFrom: 'kpis',
    totals: [t('收入', 'income'), t('成本', 'cost', 'money', { cost: true }), t('费用', 'expense'), t('营业利润', 'profit', 'money', { cost: true })],
    hint: '经营情况式利润表：收入 =（出库 − 销退 + 其他入库），支出 =（费用单 + 其他出库 + 销售成本净额）；只含已过账单据，进销存口径，非完整会计准则总账利润表。',
    columns: () => [c('item_name', '项目', { width: 260, locked: 'left', card: 'title' }), c('kind', '内容', { width: 100 }), money('prev_balance', '上期累计', { nullable: true }), money('curr_add', '本期发生', { nullable: true, card: 'sub' }), money('balance', '期末累计', { nullable: true, card: 'sub' }), pct('pct', '占比', { nullable: true })],
  }),
  finance_balance: base({
    key: 'finance_balance', menuId: 'r_balance', title: '资产负债表', group: '财务管理', listPath: '/reports/finance-balance', routeName: 'ReportFinanceBalance',
    api: '/api/erp/finance-statements', params: ({ period }) => ({ kind: 'balance', period }),
    totalsFrom: 'kpis',
    totals: [t('资产', 'assets'), t('负债', 'liabilities'), t('权益', 'equity'), t('存货', 'inventory', 'money', { cost: true }), t('应收', 'ar'), t('应付', 'ap')],
    hint: '进销存轧差口径：资产 = 存货 + 应收 + 货币资金，权益 = 资产 − 应付；只含已过账单据。',
    columns: () => [c('item_no', '项目编号', { width: 100 }), c('item_name', '项目', { width: 240, locked: 'left', card: 'title' }), money('opening_balance', '期初', { card: 'sub' }), money('curr_amt', '本期'), money('closing_balance', '期末', { card: 'sub' })],
  }),
  finance_cf: base({
    key: 'finance_cf', menuId: 'r_cf', title: '现金流量表', group: '财务管理', listPath: '/reports/finance-cf', routeName: 'ReportFinanceCf',
    api: '/api/erp/finance-statements', params: ({ period }) => ({ kind: 'cf', period }),
    totals: [t('期初', 'opening', 'money', { sum: true }), t('本期流入', 'inflow', 'money', { sum: true }), t('本期流出', 'outflow', 'money', { sum: true }), t('净流入', 'net_inflow', 'money', { sum: true })],
    hint: '按结算账户（科目）汇总：净流入 = 收款 + 其他收入 − 付款 − 费用；资金流水暂归集到首个账户。「账户收支分析(旧)」就是这一页。',
    columns: () => [c('acct_code', '科目编号', { width: 120 }), c('acct_name', '科目名称', { width: 200, locked: 'left', card: 'title' }), money('opening', '期初'), money('inflow', '资金流入'), money('outflow', '资金流出'), money('net_inflow', '资金净流入', { card: 'sub' }), money('balance', '本期余额', { card: 'sub' })],
  }),
});

// ===== 第十批：地址管理（往来单位通讯录，只读，/api/erp/address-book）=====
Object.assign(REPORT_KINDS, {
  address_book: base({
    key: 'address_book', menuId: 'a_addr', title: '地址管理', group: '档案', listPath: '/archives/address', routeName: 'ArchiveAddress',
    api: '/api/erp/address-book', periodAware: false,
    params: () => ({}),
    transform: (rows) => rows.map((r) => ({ ...r, kind: { customer: '客户', supplier: '供应商', both: '客户 / 供应商' }[str(r.kind)] || str(r.kind) })),
    chips: [{ key: 'kind', label: '类型', options: [{ value: '客户', label: '客户' }, { value: '供应商', label: '供应商' }], test: (r, v) => r.kind.includes(v) }],
    totals: [t('往来单位', 'name', 'int', { count: true })],
    hint: '客户 / 供应商的联系人、电话、地址一览（只读；要改请到客户 / 供应商档案里改）。',
    columns: () => [c('name', '往来单位', { width: 240, locked: 'left', card: 'title' }), c('kind', '类型', { width: 110, card: 'sub' }), c('contact', '联系人', { width: 120 }), c('phone', '电话', { width: 140 }), c('address', '地址 / 备注', { width: 320 })],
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
export function buildParams(kind, { period = '', dim = '', page = 1 } = {}) {
  const K = reportKind(kind);
  return K.params({ period: period || DEFAULT_PERIOD, dim: dim || defaultDim(kind), limit: K.limit, page });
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
      if (col.nullable && (v == null || v === '')) out[col.prop] = null;
      else out[col.prop] = ['money', 'qty', 'int', 'pct', 'price'].includes(col.type) ? num(v) : str(v);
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
  if (type === 'price') return num(v).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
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
