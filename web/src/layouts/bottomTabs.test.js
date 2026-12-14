import test from 'node:test';
import assert from 'node:assert/strict';
import { BOTTOM_TABS, activeTab, hasOwnHeader, hidesBottomTabs } from './bottomTabs.js';

test('底部 Tab 七个：首页 / 客户 / 商品 / 报表 / 沟通 / coder / 我的（coder 插在沟通与我的之间）', () => {
  assert.deepEqual(BOTTOM_TABS.map((t) => t.label), ['首页', '客户', '商品', '报表', '沟通', 'coder', '我的']);
  assert.deepEqual(BOTTOM_TABS.map((t) => t.to), ['/', '/customers', '/goods', '/reports', '/chat', '/smart/code', '/me']);
});

test('activeTab 按路径高亮；首页只在 / 与四宫格分组页高亮；未知路径无高亮', () => {
  assert.equal(activeTab('/'), 'home');
  assert.equal(activeTab('/m/group/purchase'), 'home');
  assert.equal(activeTab('/m/group/finance'), 'home');
  assert.equal(activeTab('/customers'), 'customer');
  assert.equal(activeTab('/suppliers'), 'customer');
  assert.equal(activeTab('/goods'), 'goods');
  assert.equal(activeTab('/reports'), 'report');
  assert.equal(activeTab('/m/group/reports'), 'report');
  assert.equal(activeTab('/chat'), 'chat');
  assert.equal(activeTab('/chat/report'), 'chat');
  assert.equal(activeTab('/chat/dm/%E5%88%98%E6%AF%85'), 'chat');
  assert.equal(activeTab('/smart/code'), 'coder');
  assert.equal(activeTab('/smart/code/x'), 'coder');
  assert.equal(activeTab('/me'), 'me');
  assert.equal(activeTab('/settings'), 'me');
  assert.equal(activeTab('/m/group/archive'), 'me');
  assert.equal(activeTab('/sales/orders'), '');
  assert.equal(activeTab('/reports/customer-recon'), '');
});

test('全屏编辑页（cacheName 以 Edit 结尾）隐藏底部 Tab，避免与保存栏叠两条底栏', () => {
  assert.equal(hidesBottomTabs({ cacheName: 'SaleOrderEdit' }), true);
  assert.equal(hidesBottomTabs({ cacheName: 'PurchaseOrdersEdit' }), true);
  assert.equal(hidesBottomTabs({ cacheName: 'Goods' }), false);
  assert.equal(hidesBottomTabs({ cacheName: 'ChatRoom', hideTabs: true }), true);
  assert.equal(hidesBottomTabs({ cacheName: 'ChatHome' }), false);
  assert.equal(hidesBottomTabs({}), false);
  assert.equal(hidesBottomTabs(undefined), false);
});

test('自带页头的页面：七个 Tab 根页 + 功能分组页；其余页保留壳层顶栏', () => {
  for (const p of ['/', '/customers', '/suppliers', '/goods', '/reports', '/me', '/chat', '/chat/report', '/chat/dm/%E5%88%98%E6%AF%85', '/smart/code', '/m/group/sales', '/m/group/reports']) assert.equal(hasOwnHeader(p), true, p);
  for (const p of ['/sales/orders', '/goods/combo', '/reports/customer-recon', '/settings', '/stock']) assert.equal(hasOwnHeader(p), false, p);
});
