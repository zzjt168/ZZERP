import test from 'node:test';
import assert from 'node:assert/strict';
import { BOTTOM_TABS, activeTab, hidesBottomTabs } from './bottomTabs.js';

test('底部 Tab 恰好四个：工作台 / 开单 / 查库存 / 我的', () => {
  assert.deepEqual(BOTTOM_TABS.map((t) => t.label), ['工作台', '开单', '查库存', '我的']);
  assert.deepEqual(BOTTOM_TABS.map((t) => t.to), ['/', '/sales/orders/new', '/stock', '/settings']);
});

test('activeTab 按路径高亮；首页只在 / 高亮；未知路径无高亮', () => {
  assert.equal(activeTab('/'), 'home');
  assert.equal(activeTab('/sales/orders'), 'bill');
  assert.equal(activeTab('/stock'), 'stock');
  assert.equal(activeTab('/settings'), 'me');
  assert.equal(activeTab('/goods'), '');
});

test('全屏编辑页（cacheName 以 Edit 结尾）隐藏底部 Tab，避免与保存栏叠两条底栏', () => {
  assert.equal(hidesBottomTabs({ cacheName: 'SaleOrderEdit' }), true);
  assert.equal(hidesBottomTabs({ cacheName: 'PurchaseOrdersEdit' }), true);
  assert.equal(hidesBottomTabs({ cacheName: 'Goods' }), false);
  assert.equal(hidesBottomTabs({}), false);
  assert.equal(hidesBottomTabs(undefined), false);
});
