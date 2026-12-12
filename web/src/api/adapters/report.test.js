import test from 'node:test';
import assert from 'node:assert/strict';
import {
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

test('REPORT_KINDS：8 种报表，路径 / 路由名 / 菜单 id 不重复，每种都有接口、列、默认维度合法', () => {
  const ks = Object.values(REPORT_KINDS);
  assert.equal(ks.length, 8);
  for (const p of ['listPath', 'routeName', 'menuId', 'key']) assert.equal(new Set(ks.map((x) => x[p])).size, 8, p);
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
