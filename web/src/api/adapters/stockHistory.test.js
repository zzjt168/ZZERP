import test from 'node:test';
import assert from 'node:assert/strict';
import { HISTORY_LIMIT, STOCK_HISTORY_PAGE, historyParams, isHistoryTruncated, normalizeHistory, normalizeHistoryRow, pickHistorySku } from './stockHistory.js';

test('historyParams：sku 必带，仓库 / 日期有才带', () => {
  assert.deepEqual(historyParams({ sku: ' A-1 ' }), { sku: 'A-1', limit: HISTORY_LIMIT });
  assert.deepEqual(historyParams({ sku: 'A-1', warehouse: '默认仓', range: ['2026-12-01', '2026-12-12'] }), {
    sku: 'A-1', limit: HISTORY_LIMIT, warehouse: '默认仓', start_date: '2026-12-01', end_date: '2026-12-12',
  });
  assert.deepEqual(historyParams({ sku: 'A', range: [] }), { sku: 'A', limit: HISTORY_LIMIT });
  assert.equal(historyParams().sku, '');
});

test('normalizeHistory：汇总 + 流水，脏数据不崩', () => {
  const h = normalizeHistory({
    sku: 'A-1', name: '端子', unit: 'PCS', warehouse: '',
    summary: { opening_qty: '5', total_in: 100, total_out: 20, closing_qty: 85 },
    rows: [{ date: '2026-12-12 10:00:00', biz_type: '入库', doc_name: '进货单', doc_no: 'JHD1', qty_before: 5, qty_in: 100, qty_out: 0, qty_after: 105, warehouse: '默认仓', partner: '某供应商', confirmed_by: '陈犇', remark: 'x' }, null, 7],
  });
  assert.deepEqual(h.summary, { opening: 5, totalIn: 100, totalOut: 20, closing: 85 });
  assert.equal(h.rows.length, 1);
  assert.equal(h.rows[0].date, '2026-12-12');
  assert.equal(h.rows[0].qtyAfter, 105);
  assert.equal(h.rows[0].docName, '进货单');
  assert.equal(h.rows[0].id, 'h0');
  assert.deepEqual(normalizeHistory(null).summary, { opening: 0, totalIn: 0, totalOut: 0, closing: 0 });
  assert.equal(normalizeHistoryRow(undefined).qtyIn, 0);
});

test('pickHistorySku：编号 / 条码完全相等优先，唯一候选直接取，多个返回 null', () => {
  const a = { sku: 'A-1', barcode: '690', memCode: 'AY', name: '甲' };
  const b = { sku: 'A-10', barcode: '', memCode: '', name: '乙' };
  assert.equal(pickHistorySku([a, b], 'a-1'), a);
  assert.equal(pickHistorySku([a, b], '690'), a);
  assert.equal(pickHistorySku([a, b], 'ay'), a);
  assert.equal(pickHistorySku([a, b], 'A'), null);
  assert.equal(pickHistorySku([b], '乙'), b);
  assert.equal(pickHistorySku([], 'x'), null);
  assert.equal(pickHistorySku([a], ''), null);
});

test('isHistoryTruncated / 页面配置', () => {
  assert.equal(isHistoryTruncated(new Array(HISTORY_LIMIT).fill({})), true);
  assert.equal(isHistoryTruncated([{}]), false);
  assert.equal(STOCK_HISTORY_PAGE.listPath, '/stock/history');
  assert.equal(STOCK_HISTORY_PAGE.routeName, 'StockHistory');
});
