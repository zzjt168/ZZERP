import test from 'node:test';
import assert from 'node:assert/strict';
import {
  applyChips,
  DEFAULT_PERIOD,
  PERIOD_OPTIONS,
  REPORT_KINDS,
  buildParams,
  defaultDim,
  filterReportRows,
  formatCell,
  isTruncated,
  normalizeReportRows,
  periodLabel,
  reportKind,
  reportTotals,
  visibleColumns,
  visibleTotals,
} from './report.js';

// 夹具字段取自本地后端的真实响应
const salesRows = [
  { partner_name: '探针客户', name: '探针客户', sales_count: 2, qty: 30, out_amt: 32, ret_amt: 0, sales_amt: 32, sales_cost: 15, gross_profit: 17, margin_pct: 53.12, share_pct: 100, ar_balance: 32, receipt_amt: 0, junk: 'x' },
  null,
];
const salesData = { ok: true, kpis: { sales_amt: 32, sales_cost: 15, gross_profit: 17, margin_pct: 53.12, receipt_amt: 0 }, totals: { sales_amt: 99 }, rows: salesRows };

test('REPORT_KINDS：56 种报表，路径 / 路由名 / 菜单 id 不重复，每种都有接口、列、默认维度合法', () => {
  const ks = Object.values(REPORT_KINDS);
  assert.equal(ks.length, 56);
  for (const p of ['listPath', 'routeName', 'menuId', 'key']) assert.equal(new Set(ks.map((x) => x[p])).size, 56, p);
  for (const K of ks) {
    assert.ok(K.api.startsWith('/api/erp/'), K.key);
    const dim = defaultDim(K.key);
    if (K.dim) assert.ok(K.dim.options.some((o) => o.value === dim), `${K.key} 默认维度不在选项里`);
    const cols = K.columns(dim);
    assert.ok(cols.length >= 5, K.key);
    assert.equal(new Set(cols.map((x) => x.prop)).size, cols.length, `${K.key} 列 prop 重复`);
    assert.ok(cols.some((x) => x.card === 'title'), `${K.key} 没有卡片标题列`);
  }
  assert.equal(reportKind('nope').key, 'sales_analysis');
  assert.equal(REPORT_KINDS.warehouse_summary.periodAware, false);
});

test('期间：10 个命名区间，默认本月，标签', () => {
  assert.equal(PERIOD_OPTIONS.length, 10);
  assert.equal(DEFAULT_PERIOD, 'month');
  assert.equal(periodLabel(''), '本月');
  assert.equal(periodLabel('last_year'), '去年');
  assert.equal(periodLabel('all'), '不限日期');
});

test('buildParams：缺省走本月 + 默认维度；各报表映射到后端参数名', () => {
  assert.deepEqual(buildParams('sales_analysis'), { kind: 'sales', period: 'month', dim: 'partner' });
  assert.deepEqual(buildParams('sales_analysis', { period: 'year', dim: 'product' }), { kind: 'sales', period: 'year', dim: 'product' });
  assert.deepEqual(buildParams('purchase_analysis', { period: 'week' }), { kind: 'purchase', period: 'week' });
  assert.deepEqual(buildParams('sales_detail'), { kind: 'detail', period: 'month', limit: 2000 });
  assert.deepEqual(buildParams('sales_daily', { dim: 'month' }), { kind: 'daily', period: 'month', granularity: 'month' });
  assert.deepEqual(buildParams('sales_rank'), { kind: 'rank', period: 'month', rank_dim: 'product', order_by: 'amt' });
  assert.deepEqual(buildParams('profit', { dim: 'partner', period: 'all' }), { period: 'all', dim: 'partner', limit: 500 });
  assert.deepEqual(buildParams('warehouse_summary', { period: 'year' }), {});
});

test('列：随维度变化；成本类列在没有成本查看权限时去掉', () => {
  const byPartner = reportKind('sales_analysis').columns('partner').map((c) => c.prop);
  const byProduct = reportKind('sales_analysis').columns('product').map((c) => c.prop);
  assert.ok(byPartner.includes('ar_balance') && !byProduct.includes('ar_balance'));
  assert.ok(byProduct.includes('sku') && !byPartner.includes('sku'));
  assert.equal(reportKind('sales_analysis').columns('salesperson').find((c) => c.prop === 'name').label, '业务员');
  assert.equal(reportKind('sales_rank').columns('product')[1].label, '商品名称');
  assert.equal(reportKind('sales_rank').columns('partner').find((c) => c.prop === 'name').from, 'dim_name');
  const full = visibleColumns('profit', 'salesperson', true).map((c) => c.prop);
  const noCost = visibleColumns('profit', 'salesperson', false).map((c) => c.prop);
  assert.ok(full.includes('cost_amt') && full.includes('gross') && full.includes('margin_pct'));
  assert.deepEqual(noCost, ['dim_name', 'bill_cnt', 'qty', 'amt', 'share_pct']);
  assert.ok(visibleTotals('profit', false).every((x) => !x.cost));
  assert.equal(visibleTotals('profit', true).length, 4);
});

test('normalizeReportRows：只取声明的列，from 别名，数字 / 文本兜底，行键是序号', () => {
  const rows = normalizeReportRows(salesRows, 'sales_analysis', 'partner');
  assert.equal(rows.length, 1);
  assert.equal(rows[0].id, 'r0');
  assert.equal(rows[0].name, '探针客户');
  assert.equal(rows[0].sales_amt, 32);
  assert.equal('junk' in rows[0], false);
  const rank = normalizeReportRows([{ rank: 1, dim_name: '探针客户', bill_cnt: '2', base_qty: 30, sales_amt: 32, share_pct: 100 }], 'sales_rank', 'partner');
  assert.equal(rank[0].name, '探针客户');
  assert.equal(rank[0].bill_cnt, 2);
  assert.deepEqual(normalizeReportRows(null, 'profit', 'partner'), []);
});

test('formatCell：money 两位 / qty 去尾零 / pct 带 % / int / date', () => {
  assert.equal(formatCell('money', 1234.5), '1,234.50');
  assert.equal(formatCell('money', null), '0.00');
  assert.equal(formatCell('qty', 12.340000), '12.34');
  assert.equal(formatCell('qty', 1000), '1,000');
  assert.equal(formatCell('pct', 53.121), '53.12%');
  assert.equal(formatCell('int', '3.2'), '3');
  assert.equal(formatCell('date', '2026-12-12 10:00:00'), '2026-12-12');
  assert.equal(formatCell('text', null), '');
});

test('filterReportRows：只在文本 / 日期列里多词匹配，数字列不参与', () => {
  const rows = normalizeReportRows([{ doc_no: 'XSD1', partner_name: '宏达', product_name: '端子', sale_qty: 12345, doc_date: '2026-12-12' }], 'sales_detail', '');
  assert.equal(filterReportRows(rows, 'sales_detail', '', '宏达 端子').length, 1);
  assert.equal(filterReportRows(rows, 'sales_detail', '', '2026-12').length, 1);
  assert.equal(filterReportRows(rows, 'sales_detail', '', '12345').length, 0);
  assert.equal(filterReportRows(rows, 'sales_detail', '', '').length, 1);
});

test('reportTotals：优先接口汇总（kpis / totals），sum 项对当前行求和，无来源的比值不显示，无成本权限去掉成本项', () => {
  const rows = normalizeReportRows(salesRows, 'sales_analysis', 'partner');
  const t = reportTotals('sales_analysis', salesData, rows, true);
  assert.deepEqual(t.map((x) => x.label), ['销售额', '销售成本', '毛利', '毛利率', '回款']);
  assert.equal(t[0].text, '32.00');
  assert.equal(t[3].text, '53.12%');
  assert.deepEqual(reportTotals('sales_analysis', salesData, rows, false).map((x) => x.label), ['销售额', '回款']);
  // totalsFrom=totals 的报表读 totals
  const detail = reportTotals('sales_detail', { totals: { sales_amt: 32, actual_qty: 30, gross: 17 } }, [], true);
  assert.equal(detail.find((x) => x.label === '销售金额').value, 32);
  // 仓库汇总：sum 项对行求和
  const wh = normalizeReportRows([{ warehouse: '默认仓', sku_count: 2, stock_qty: 70, reserved_qty: 0, available_qty: 70, stock_amt: 35 }, { warehouse: '二仓', sku_count: 1, stock_qty: 20, reserved_qty: 5, available_qty: 15, stock_amt: 6 }], 'warehouse_summary', '');
  const wt = reportTotals('warehouse_summary', {}, wh, true);
  assert.deepEqual(wt.map((x) => [x.label, x.value]), [['SKU 数', 3], ['实际库存', 90], ['订单占用', 5], ['可用库存', 85], ['存货金额', 41]]);
  // 没有来源的比值项（毛利率）不显示
  assert.equal(reportTotals('profit', { totals: { amt: 10 } }, [], true).some((x) => x.label === '毛利率'), false);
});

test('isTruncated：只有明细类报表触顶 limit 才提示', () => {
  assert.equal(isTruncated('sales_detail', new Array(2000).fill({})), true);
  assert.equal(isTruncated('sales_detail', new Array(10).fill({})), false);
  assert.equal(isTruncated('profit', new Array(500).fill({})), false);
});

test('订单执行表：销售 / 进货共用列，type 区分，行点击进订单，前端「未完成 / 已完成」筛选', () => {
  assert.deepEqual(buildParams('so_exec'), { type: 'so', limit: 2000 });
  assert.deepEqual(buildParams('po_exec', { period: 'year' }), { type: 'po', limit: 2000 });
  assert.equal(reportKind('so_exec').columns('').find((x) => x.prop === 'partner_name').label, '客户');
  assert.equal(reportKind('po_exec').columns('').find((x) => x.prop === 'partner_name').label, '供应商');
  assert.equal(reportKind('so_exec').periodAware, false);
  const rows = normalizeReportRows(
    [
      { order_id: 17, doc_no: 'XSDD1', partner_name: '甲', order_qty: 10, fulfilled_qty: 10, open_qty: 0, order_amt: 10, exec_pct: 100, exec_state: '已完成' },
      { order_id: 18, doc_no: 'XSDD2', partner_name: '乙', order_qty: 10, fulfilled_qty: 4, open_qty: 6, order_amt: 10, open_amt: 6, exec_pct: 40, exec_state: '部分调用' },
    ],
    'so_exec',
    '',
  );
  assert.equal(rows[1].order_id, 18);
  assert.equal(reportKind('so_exec').rowPath(rows[1]), '/sales/orders/18');
  assert.equal(reportKind('po_exec').rowPath(rows[1]), '/purchase/orders/18');
  assert.deepEqual(applyChips(rows, 'so_exec', { state: 'open' }).map((r) => r.doc_no), ['XSDD2']);
  assert.deepEqual(applyChips(rows, 'so_exec', { state: 'done' }).map((r) => r.doc_no), ['XSDD1']);
  assert.equal(applyChips(rows, 'so_exec', {}).length, 2);
  assert.equal(applyChips(rows, 'so_exec', { state: '' }).length, 2);
  assert.deepEqual(reportTotals('so_exec', {}, rows, true).map((x) => [x.label, x.value]), [['订货金额', 20], ['已转金额', 0], ['未转金额', 6], ['未转数量', 6]]);
  assert.equal(isTruncated('so_exec', new Array(2000).fill({})), true);
});

test('库存预警 / 预警统计 / 负库存 / 零库存', () => {
  assert.deepEqual(buildParams('stock_warning'), { limit: 2000 });
  assert.deepEqual(buildParams('negative_stock'), { kind: 'negative_stock', limit: 500 });
  assert.deepEqual(buildParams('zero_stock'), { kind: 'zero_stock', limit: 500 });
  const low = [
    { sku: 'A', name: '甲', warehouse: '默认仓', unit: 'PCS', stock_qty: 3, warn_qty: 10, stock_amt: 1.5 },
    { sku: 'B', name: '乙', warehouse: '默认仓', stock_qty: 8, warn_qty: 10, stock_amt: 4 },
    { sku: 'C', name: '丙', warehouse: '二仓', stock_qty: 1, warn_qty: 10, stock_amt: 0.5 },
  ];
  const w = normalizeReportRows(low, 'stock_warning', '');
  assert.deepEqual(w.map((r) => r.gap), [7, 2, 9]);
  assert.deepEqual(reportTotals('stock_warning', {}, w, true).map((x) => [x.label, x.value]), [['预警商品', 3], ['预警库存合计', 12], ['存货金额', 6]]);
  assert.deepEqual(reportTotals('stock_warning', {}, w, false).map((x) => x.label), ['预警商品', '预警库存合计']);
  const g = normalizeReportRows(low, 'stock_warn_stats', '');
  assert.deepEqual(g.map((r) => [r.warehouse, r.sku_count, r.stock_qty, r.min_qty]), [['默认仓', 2, 11, 3], ['二仓', 1, 1, 1]]);
  assert.deepEqual(normalizeReportRows([], 'stock_warn_stats', ''), []);
  const neg = normalizeReportRows([{ sku: 'N1', name: '负商品', warehouse: '默认仓', qty: -5, unit_cost: 0.5, cost_amt: -2.5, unit: 'PCS', brand: '', spec: '' }], 'negative_stock', '');
  assert.equal(neg[0].qty, -5);
  assert.equal(reportTotals('negative_stock', { totals: { sku_cnt: 1, qty: -5, cost_amt: -2.5 } }, neg, true).length, 3);
  assert.deepEqual(visibleColumns('negative_stock', '', false).map((c) => c.prop).filter((p) => ['unit_cost', 'cost_amt'].includes(p)), []);
  const zero = normalizeReportRows([{ sku: 'Z1', name: '零商品', qty: 0, last_biz_date: '2026-08-01 00:00:00', idle_days: 133, category: '', brand: '', spec: '', unit: 'PCS' }], 'zero_stock', '');
  assert.equal(zero[0].idle_days, 133);
  assert.equal(formatCell('date', zero[0].last_biz_date), '2026-08-01');
});

test('未完成订单表：biz-report，行点击按单据类型进销售 / 进货订单（原始 id 存 rawId，不盖行键）', () => {
  assert.deepEqual(buildParams('open_orders'), { kind: 'r_open_orders', limit: 500 });
  const rows = normalizeReportRows(
    [
      { id: 41, doc_no: 'JHDD1', doc_type: 'po', doc_date: '2026-12-12', partner_name: '厂', state: '已过账', qty: 10, amt: 3, type_label: '进货订单' },
      { id: 7, doc_no: 'XSDD1', doc_type: 'so', doc_date: '2026-12-11', partner_name: '客', state: '部分调用', qty: 5, amt: 9, type_label: '销售订单' },
    ],
    'open_orders',
    '',
  );
  assert.deepEqual(rows.map((r) => r.id), ['r0', 'r1']);
  assert.deepEqual(rows.map((r) => reportKind('open_orders').rowPath(r)), ['/purchase/orders/41', '/sales/orders/7']);
  assert.deepEqual(reportTotals('open_orders', {}, rows, true).map((x) => [x.label, x.value]), [['订单数', 2], ['金额', 12]]);
});

test('第七批 biz-report 报表：参数 / 行 / 空值 / 筛选标签', () => {
  assert.deepEqual(buildParams('gross_rank'), { kind: 'r_gross_rank', limit: 500 });
  assert.deepEqual(buildParams('stock_aging'), { kind: 'stock_aging', limit: 500 });
  assert.deepEqual(buildParams('doc_stats'), {});

  // 空值：未销售天数 / 库龄为 null 时保持 null（页面显示空，不是 0）
  const slow = normalizeReportRows([{ sku: 'A', name: 'a', stock_qty: 3, days_unsold: null, last_sell_date: null }, { sku: 'B', name: 'b', days_unsold: 40 }], 'slow_moving');
  assert.equal(slow[0].days_unsold, null);
  assert.equal(slow[1].days_unsold, 40);

  // 操作员日报：单据类型转中文
  const op = normalizeReportRows([{ person: '陈犇', doc_type: 'outbound', draft_n: 1, conf_n: 2, void_n: 0, cnt: 3, qty: 5, amt: 9 }], 'op_daily');
  assert.equal(op[0].doc_type, '销售单');

  // 客户分层：分层合计 / 客户明细 两个标签
  const tier = normalizeReportRows([{ tier: '小额(<1千)', name: '（分层合计）', balance: null, count: 5 }, { tier: '小额(<1千)', name: '甲客户', balance: 12, count: null, contact: '', phone: '' }], 'tier');
  assert.equal(applyChips(tier, 'tier', { kind: 'sum' }).length, 1);
  assert.equal(applyChips(tier, 'tier', { kind: 'detail' })[0].name, '甲客户');
  assert.equal(tier[1].count, null);

  // 复购 / 库龄 / ABC 标签
  const rep = normalizeReportRows([{ name: 'a', exception_flag: '异常' }, { name: 'b', exception_flag: '正常' }], 'repurchase');
  assert.deepEqual(applyChips(rep, 'repurchase', { flag: '异常' }).map((r) => r.name), ['a']);
  const ag = normalizeReportRows([{ sku: 'a', age_bucket: '0-30天' }, { sku: 'b', age_bucket: '180天以上' }], 'stock_aging');
  assert.deepEqual(applyChips(ag, 'stock_aging', { bucket: '180天以上' }).map((r) => r.sku), ['b']);
  const abc = normalizeReportRows([{ sku: 'a', abc: 'A' }, { sku: 'b', abc: 'C' }], 'stock_abc');
  assert.equal(applyChips(abc, 'stock_abc', { abc: 'C' }).length, 1);

  // 合计栏取 biz-report 返回的 totals
  const dist = reportTotals('stock_dist', { totals: { row_cnt: 10, multi_wh_sku: 1, qty: 548, cost_amt: 225.8 } }, []);
  assert.deepEqual(dist.map((x) => x.label), ['行数', '多仓商品', '库存数量', '库存金额']);
  assert.equal(dist[3].text, '225.80');
  assert.deepEqual(reportTotals('stock_dist', { totals: { cost_amt: 1 } }, [], false).map((x) => x.label).includes('库存金额'), false);
});

test('价格跟踪：进货 / 销售两个维度，分页参数，行跳转，单价最多 4 位小数', () => {
  const K = REPORT_KINDS.price_track;
  assert.deepEqual(buildParams('price_track', { dim: 'sell', page: 3 }), { side: 'sell', page: 3, page_size: 200 });
  assert.deepEqual(buildParams('price_track'), { side: 'buy', page: 1, page_size: 200 });
  assert.equal(K.columns('buy')[0].label, '供应商名称');
  assert.equal(K.columns('sell')[0].label, '客户名称');
  assert.equal(K.columns('sell').find((x) => x.prop === 'last_date').label, '最近销售时间');
  const rows = normalizeReportRows([{ partner: '甲', product_name: 'P', sku: 'S', last_price: 0.4, last_date: '2026-12-12', last_doc_no: 'JHD1', doc_id: 40, side: 'buy' }], 'price_track', 'buy');
  assert.equal(K.rowPath(rows[0]), '/purchase/inbound/40');
  assert.equal(K.rowPath({ doc_id: 7, side: 'sell' }), '/sales/outbound/7');
  assert.equal(K.rowPath({ side: 'buy' }), '');
  assert.equal(formatCell('price', 0.4), '0.40');
  assert.equal(formatCell('price', 0.12345), '0.1235');
});

test('第八批 flow-stats：一份配置 6 页，维度决定列，参数带单据类型 / 标签', () => {
  assert.deepEqual(buildParams('inbound_stats', { period: 'month', dim: 'product' }), { type: 'inbound', dim: 'product', period: 'month', limit: 500 });
  assert.deepEqual(buildParams('transfer_stats', { period: 'week', dim: 'day' }), { type: 'stock_transfer', dim: 'day', period: 'week', limit: 500 });
  assert.deepEqual(buildParams('asm_stats', { dim: 'warehouse' }), { type: 'stock_adjust', dim: 'warehouse', period: 'month', limit: 500, tag: '[拆装]' });
  const K = REPORT_KINDS.outbound_stats;
  assert.deepEqual(K.columns('product').map((x) => x.label).slice(0, 2), ['商品名称', '商品编号']);
  assert.equal(K.columns('warehouse')[0].label, '仓库');
  assert.equal(K.columns('day')[0].type, 'date');
  const rows = normalizeReportRows([{ dim_key: 'S1', dim_name: '甲', bill_cnt: 2, qty: 30, amt: 32, cost_amt: 15 }], 'outbound_stats', 'product');
  assert.equal(rows[0].dim_name, '甲');
  assert.equal(rows[0].cost_amt, 15);
  assert.equal(reportTotals('outbound_stats', { totals: { bill_cnt: 2, qty: 30, amt: 32, cost_amt: 15 } }, [], false).map((x) => x.label).join(','), '笔数,数量,金额');
});

test('第八批：商品 / 客户销售分析是销售分析的固定维度别名（商品进货分析并入进货分析）', () => {
  assert.equal(defaultDim('product_sales_analysis'), 'product');
  assert.equal(defaultDim('customer_sales_analysis'), 'partner');
  assert.deepEqual(buildParams('product_sales_analysis'), { kind: 'sales', period: 'month', dim: 'product' });
});

test('第八批：财务三表 / 往来统计 / 费用报表', () => {
  assert.deepEqual(buildParams('finance_pl', { period: 'last_month' }), { kind: 'pl', period: 'last_month' });
  assert.deepEqual(buildParams('finance_cf'), { kind: 'cf', period: 'month' });
  assert.deepEqual(buildParams('partner_stats', { dim: 'supplier' }), { kind: 'supplier' });
  assert.equal(REPORT_KINDS.partner_stats.columns('supplier')[0].label, '供应商');
  // 利润表：汇总行 + 收入 / 支出构成行
  const j = {
    rows: [{ item_name: '【收入】', prev_balance: 1000, curr_add: 235.5, balance: 1235.5 }],
    income_items: [{ label: '主营业务收入', amt: 70.5, pct: 29.94 }],
    expense_items: [{ label: '财务费用', amt: 1.5, pct: 2.83 }],
  };
  const pl = normalizeReportRows(REPORT_KINDS.finance_pl.rowsFrom(j), 'finance_pl');
  assert.equal(pl.length, 3);
  assert.equal(pl[0].balance, 1235.5);
  assert.equal(pl[1].item_name, '收入构成 · 主营业务收入');
  assert.equal(pl[1].prev_balance, null);
  assert.equal(pl[2].kind, '支出构成');
  assert.deepEqual(applyChips(pl, 'finance_pl', { kind: '收入构成' }).map((r) => r.item_name), ['收入构成 · 主营业务收入']);
  // 资产负债表：kpis 当合计栏；没有成本权限时看不到存货
  const bs = reportTotals('finance_balance', { kpis: { assets: 10, liabilities: 4, equity: 6, inventory: 3, ar: 5, ap: 4 } }, []);
  assert.deepEqual(bs.map((x) => x.label), ['资产', '负债', '权益', '存货', '应收', '应付']);
  assert.equal(reportTotals('finance_balance', { kpis: { assets: 10, inventory: 3 } }, [], false).some((x) => x.label === '存货'), false);
  const ex = normalizeReportRows([{ section: '按月', ym: '2026-12', subject: '', cnt: 2, amt: 5 }, { section: '按科目/摘要', ym: '', subject: '运输公司', cnt: 2, amt: 5 }], 'expense_report');
  assert.equal(applyChips(ex, 'expense_report', { section: '按月' }).length, 1);
});

test('第九批：价格跟踪「隐藏所选」批量操作配置', () => {
  const B = REPORT_KINDS.price_track.batch;
  assert.equal(B.key, 'hide');
  assert.equal(B.api, '/api/erp/price-track/hide');
  assert.equal(B.perm, 'erp.reports.view');
  const rows = normalizeReportRows([{ partner: '甲', product_name: 'P', sku: 'S', last_price: 1, doc_id: 3, side: 'buy', hide_key: 'buy|甲|S' }], 'price_track', 'buy');
  assert.equal(rows[0].hide_key, 'buy|甲|S');
  assert.deepEqual(B.body(rows, 'buy'), { side: 'buy', keys: [{ hide_key: 'buy|甲|S', partner: '甲', sku: 'S', product_name: 'P' }], hide: true });
  assert.equal(B.body(rows, 'sell').side, 'sell');
  assert.match(B.confirm(3), /3 条/);
  assert.equal(B.done({ changed: 2 }, 3), '已隐藏 2 条');
  assert.equal(B.done({}, 3), '已隐藏 3 条');
  assert.equal(REPORT_KINDS.sales_analysis.batch, null);
});

test('第十批：地址管理（只读通讯录）类型转中文 + 类型标签', () => {
  const rows = normalizeReportRows([
    { name: '甲客户', kind: 'customer', contact: '张', phone: '138', address: '深圳' },
    { name: '乙供应商', kind: 'supplier', contact: '', phone: '', address: '' },
    { name: '丙', kind: 'both' },
  ], 'address_book');
  assert.deepEqual(rows.map((r) => r.kind), ['客户', '供应商', '客户 / 供应商']);
  assert.deepEqual(applyChips(rows, 'address_book', { kind: '客户' }).map((r) => r.name), ['甲客户', '丙']);
  assert.equal(REPORT_KINDS.address_book.listPath, '/archives/address');
});

test('第十一批：进货走势按粒度取 purchase-report?kind=daily；价格跟踪「已隐藏」维度可恢复', () => {
  assert.deepEqual(buildParams('purchase_trend', { period: 'month', dim: 'week' }), { kind: 'daily', period: 'month', granularity: 'week' });
  assert.equal(defaultDim('purchase_trend'), 'day');
  assert.deepEqual(reportTotals('purchase_trend', { totals: { purchase_amt: 24, in_amt: 30, ret_amt: 6, purchase_qty: 8 } }, []).map((x) => x.text), ['24.00', '30.00', '6.00', '8']);

  const P = REPORT_KINDS.price_track;
  assert.deepEqual(buildParams('price_track', { dim: 'sell', page: 2 }), { side: 'sell', page: 2, page_size: 200 });
  assert.deepEqual(buildParams('price_track', { dim: 'buy_hidden' }), { side: 'buy', page: 1, page_size: 200, hidden: 1 });
  assert.deepEqual(buildParams('price_track', { dim: 'sell_hidden', page: 3 }), { side: 'sell', page: 3, page_size: 200, hidden: 1 });
  assert.equal(P.columns('sell_hidden')[0].label, '客户名称');
  assert.equal(P.columns('buy_hidden')[0].label, '供应商名称');
  // 正常维度 = 隐藏所选；已隐藏维度 = 恢复所选（hide:false，侧别跟着维度）
  assert.equal(P.batchByDim('buy').key, 'hide');
  assert.equal(P.batchByDim('sell_hidden').key, 'restore');
  const rows = [{ hide_key: 'sell|甲|S', partner: '甲', sku: 'S', product_name: 'P' }];
  assert.deepEqual(P.batchByDim('sell_hidden').body(rows, 'sell_hidden'), { side: 'sell', keys: [{ hide_key: 'sell|甲|S', partner: '甲', sku: 'S', product_name: 'P' }], hide: false });
  assert.equal(P.batchByDim('buy').body(rows, 'sell').hide, true);
  assert.equal(P.batchByDim('buy').body(rows, 'sell').side, 'sell');
  assert.equal(P.restore.done({ changed: 2 }, 5), '已恢复 2 条');
  assert.equal(REPORT_KINDS.sales_analysis.batchByDim, undefined);
});
