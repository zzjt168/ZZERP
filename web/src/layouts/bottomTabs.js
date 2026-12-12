// 手机 / 平板窄屏的应用内底部 Tab：工作台 / 开单 / 查库存 / 我的（纯数据 + 纯函数，可 node --test）。
// ≥1024 不渲染；开单、详情等全屏编辑页不显示（那里已有固定的保存栏，不叠两条底栏）。

export const BOTTOM_TABS = [
  { key: 'home', label: '工作台', to: '/', match: (p) => p === '/' },
  { key: 'bill', label: '开单', to: '/sales/orders/new', match: (p) => p.startsWith('/sales/orders') },
  { key: 'stock', label: '查库存', to: '/stock', match: (p) => p.startsWith('/stock') },
  { key: 'me', label: '我的', to: '/settings', match: (p) => p.startsWith('/settings') },
];

export function activeTab(path, tabs = BOTTOM_TABS) {
  const p = String(path || '/');
  const hit = tabs.find((t) => t.match(p));
  return hit ? hit.key : '';
}

/** 全屏编辑页：路由 cacheName 以 Edit 结尾（新增 / 详情共用） */
export function hidesBottomTabs(meta) {
  const name = meta && meta.cacheName;
  return typeof name === 'string' && name.endsWith('Edit');
}
