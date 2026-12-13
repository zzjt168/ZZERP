import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  backupFreshness,
  costDir,
  dangerReady,
  filterBackups,
  filterClosingRows,
  filterCostRows,
  formatBytes,
  initAcks,
  momText,
  normalizeBackup,
  normalizeBackupList,
  normalizeClosing,
  normalizeCostRecalc,
  normalizeInitPreview,
  normalizeInitResult,
  normalizeInitStatus,
  normalizeOverview,
  normalizeRestorePreview,
  trendPoints,
} from './systemTools.js';

test('成本重算：方向、百分比、截断与脏数据兜底', () => {
  assert.equal(costDir(1, 2), 'up');
  assert.equal(costDir(2, 1), 'down');
  assert.equal(costDir(1.0000001, 1), 'same');
  const r = normalizeCostRecalc({
    dry_run: true,
    count: 300,
    changed: 3,
    rows: [{ sku: 'A', name: '甲', old_cost: 2, new_cost: 3, in_qty: 5 }, { sku: 'B', old_cost: 0, new_cost: 1 }, null, 'x'],
  });
  assert.equal(r.rows.length, 2);
  assert.equal(r.rows[0].diff, 1);
  assert.equal(r.rows[0].pct, 50);
  assert.equal(r.rows[1].pct, null);
  assert.equal(r.truncated, true);
  assert.equal(r.changed, 3);
  assert.deepEqual(normalizeCostRecalc(null).rows, []);
  // 没有 changed 字段（旧后端）时按行推算
  assert.equal(normalizeCostRecalc({ count: 1, rows: [{ sku: 'A', old_cost: 1, new_cost: 2 }] }).changed, 1);
});

test('成本重算：按方向 / 关键字筛选', () => {
  const rows = normalizeCostRecalc({ rows: [{ sku: 'A1', name: '红线', old_cost: 1, new_cost: 2 }, { sku: 'B1', name: '蓝线', old_cost: 2, new_cost: 1 }, { sku: 'C1', name: '黑线', old_cost: 1, new_cost: 1 }] }).rows;
  assert.deepEqual(filterCostRows(rows, { dir: 'up' }).map((r) => r.sku), ['A1']);
  assert.deepEqual(filterCostRows(rows, { q: '蓝' }).map((r) => r.sku), ['B1']);
  assert.equal(filterCostRows(rows, {}).length, 3);
});

test('结存：历史 / 最近明细 / 预览', () => {
  const c = normalizeClosing({
    history: [{ at: '2026-12-01 10:00:00', sku_lines: 3, amt: 99.5 }],
    latest: { at: '2026-12-01 10:00:00', lines: 1, stock_amt: 10, rows: [{ sku: 'S', name: '品', warehouse: '默认仓', qty: 2, cost: 5, amt: 10 }] },
    preview: { lines: 4, stock_amt: 120 },
  });
  assert.equal(c.history[0].lines, 3);
  assert.equal(c.latest.rows[0].amt, 10);
  assert.deepEqual(c.preview, { lines: 4, amt: 120 });
  assert.equal(normalizeClosing({}).latest.rows.length, 0);
  assert.equal(filterClosingRows(c.latest.rows, '默认').length, 1);
  assert.equal(filterClosingRows(c.latest.rows, 'zzz').length, 0);
});

test('备份：文件大小、摘要、新鲜度提示', () => {
  assert.equal(formatBytes(500), '500 B');
  assert.equal(formatBytes(2048), '2.0 KB');
  assert.equal(formatBytes(25 * 1024 * 1024), '25.0 MB');
  const b = normalizeBackup({ id: 'zezong_erp-20261201-100000-manual', kind: 'manual', kind_label: '手动备份', created_at: '2026-12-01 10:00:00', size: 1024, counts: { documents: 5, products: 2, partners: 1 } });
  assert.equal(b.summary, '5 张单据 · 2 个商品 · 1 个往来');
  assert.equal(b.auto, false);
  assert.equal(normalizeBackup({ kind: 'pre_init' }).auto, true);
  const now = new Date('2026-12-13T12:00:00');
  assert.equal(backupFreshness('', now).level, 'none');
  assert.equal(backupFreshness('2026-12-01 10:00:00', now).level, 'old');
  assert.equal(backupFreshness('2026-12-12 10:00:00', now).level, 'fresh');
  assert.equal(backupFreshness('2026-12-13 08:00:00', now).text, '今天已有备份');
});

test('备份列表 / 筛选 / 还原预览 / 脏数据', () => {
  const l = normalizeBackupList({
    rows: [{ id: 'a', kind: 'manual', label: '月结前' }, { id: 'b', kind: 'pre_init', label: '' }, 7],
    current: { db_name: 'zezong_erp.db', size: 2048, counts: { products: 3, documents: 9, documents_confirmed: 7 } },
    events: [{ at: '2026-12-01 10:00:00', action: 'restore', user: '张', ok: false, error: '坏了' }],
  });
  assert.equal(l.rows.length, 2);
  assert.equal(l.current.dbName, 'zezong_erp.db');
  assert.equal(l.current.confirmed, 7);
  assert.equal(l.events[0].actionLabel, '还原');
  assert.equal(l.events[0].ok, false);
  assert.deepEqual(filterBackups(l.rows, { kind: 'pre_init' }).map((r) => r.id), ['b']);
  assert.deepEqual(filterBackups(l.rows, { q: '月结' }).map((r) => r.id), ['a']);
  const pv = normalizeRestorePreview({ backup: { id: 'a' }, current: {}, rows: [{ key: 'products', label: '商品', current: 5, backup: 3 }], warnings: ['x', ''] });
  assert.equal(pv.rows[0].delta, -2);
  assert.deepEqual(pv.warnings, ['x']);
  assert.deepEqual(normalizeBackupList(undefined).rows, []);
});

test('系统初始化：状态 / 预览 / 结果 / 需勾选的风险提示', () => {
  const s = normalizeInitStatus({ db_name: 'zezong_erp.db', has_business: true, has_archives: true, counts: { documents: 2 }, modes: { business: { label: 'A', desc: 'a' }, all: { label: 'B', desc: 'b' } } });
  assert.equal(s.hasBusiness, true);
  assert.deepEqual(s.modes.map((m) => m.value), ['business', 'all']);
  const p = normalizeInitPreview({ mode: 'business', rows: [{ table: 'documents', rows: 3 }, { table: 'weird', rows: 1 }], total_rows: 4, keep: ['商品'] });
  assert.equal(p.rows[0].label, '单据');
  assert.equal(p.rows[1].label, 'weird');
  const r = normalizeInitResult({ total_deleted: 3, deleted: { documents: 3, inventory: 0 }, pre_backup: { id: 'x', kind: 'pre_init' } });
  assert.deepEqual(r.deleted.map((d) => d.key), ['documents']);
  assert.equal(r.backup.id, 'x');
  const keys = (o) => initAcks(o).map((a) => a.key);
  assert.deepEqual(keys({ mode: 'business', hasBusiness: false, hasArchives: true }), ['ack_backup']);
  assert.deepEqual(keys({ mode: 'business', hasBusiness: true, hasArchives: true }), ['ack_business', 'ack_backup']);
  assert.deepEqual(keys({ mode: 'all', hasBusiness: true, hasArchives: true }), ['ack_business', 'ack_archives', 'ack_backup']);
  assert.deepEqual(keys({ mode: 'all', hasBusiness: false, hasArchives: false }), ['ack_backup']);
});

test('二次确认放行条件：确认词一字不差 + 额外输入 + 全部勾选', () => {
  const acks = [{ key: 'a' }, { key: 'b' }];
  assert.equal(dangerReady({ word: '确认还原', typed: '确认还原', acks, checked: { a: true, b: true } }), true);
  assert.equal(dangerReady({ word: '确认还原', typed: '确认', acks, checked: { a: true, b: true } }), false);
  assert.equal(dangerReady({ word: '确认还原', typed: '确认还原 ', acks, checked: { a: true, b: true } }), true, '首尾空格容忍');
  assert.equal(dangerReady({ word: '确认还原', typed: '确认还原', acks, checked: { a: true } }), false);
  assert.equal(dangerReady({ word: '确认还原', typed: '确认还原', acks, checked: {} }), false);
  assert.equal(dangerReady({ word: '确认初始化', typed: '确认初始化', extra: 'zezong_erp.db', extraTyped: '', acks: [], checked: {} }), false);
  assert.equal(dangerReady({ word: '确认初始化', typed: '确认初始化', extra: 'zezong_erp.db', extraTyped: 'zezong_erp.db' }), true);
  assert.equal(dangerReady({ acks: [{ key: 'x' }], checked: { x: true } }), true, '没有确认词时只看勾选');
  assert.equal(dangerReady({}), true);
});

test('概况：KPI / 趋势 / 排行归一化与折线坐标', () => {
  assert.equal(momText(null), '月环比 —');
  assert.equal(momText(12.345), '月环比 +12.35%');
  assert.equal(momText(-3), '月环比 -3.00%');
  const o = normalizeOverview({
    company: '公司',
    widgets: {
      kpi: { profit: 10, revenue: 100, sales_cost: 60, expense: 30, mom: { profit: 5 } },
      trend_days: [{ label: '12/1', profit: 1 }, { label: '12/2', profit: 3 }],
      accounts: [{ name: '现金', balance: 5 }],
      account_total: 5,
      arap: { ar: [{ rank: 1, name: '甲', balance: 9 }], ap: [], ar_total: 9, ap_total: 0 },
      sales_today: { amt: 7, qty: 2, bills: 1 },
      hot_products: [{ name: 'P', sku: 'S', qty: 1, amt: 2 }],
      updated_at: '12:00',
    },
  });
  assert.equal(o.kpi.revenue, 100);
  assert.equal(o.kpi.mom.profit, 5);
  assert.equal(o.accounts[0].rank, 1);
  assert.equal(o.ar[0].name, '甲');
  assert.equal(o.today.bills, 1);
  const pts = trendPoints(o.trend, 'profit');
  assert.equal(pts.length, 2);
  assert.ok(pts[1].y < pts[0].y, '值大的点在上方（y 更小）');
  assert.deepEqual(trendPoints([], 'profit'), []);
  assert.equal(normalizeOverview(null).kpi.profit, 0);
});
