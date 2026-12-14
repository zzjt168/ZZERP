// 手机 / 平板窄屏的应用内底部 Tab：首页 / 客户 / 商品 / 报表 / 沟通 / coder / 我的（其余对标管家婆 iShop，「沟通」= 今日汇报 + 同事私信；「coder」= 编程中心，嵌入 OpenChamber 连本机 Qwen3 干活；纯数据 + 纯函数，可 node --test）。
// ≥1024 不渲染；开单、详情等全屏编辑页不显示（那里已有固定的保存栏，不叠两条底栏）。

export const BOTTOM_TABS = [
  { key: 'home', label: '首页', to: '/', match: (p) => p === '/' || /^\/m\/group\/(purchase|sales|inventory|finance)\/?$/.test(p) },
  { key: 'customer', label: '客户', to: '/customers', match: (p) => p === '/customers' || p === '/suppliers' },
  { key: 'goods', label: '商品', to: '/goods', match: (p) => p === '/goods' || p.startsWith('/goods/') },
  { key: 'report', label: '报表', to: '/reports', match: (p) => p === '/reports' || p === '/m/group/reports' },
  { key: 'chat', label: '沟通', to: '/chat', match: (p) => p === '/chat' || p.startsWith('/chat/') },
  { key: 'coder', label: 'coder', to: '/smart/code', match: (p) => p === '/smart/code' || p.startsWith('/smart/code/') },
  { key: 'me', label: '我的', to: '/me', match: (p) => p === '/me' || p.startsWith('/settings') || /^\/m\/group\/(archive|settings|service)\/?$/.test(p) },
];

export function activeTab(path, tabs = BOTTOM_TABS) {
  const p = String(path || '/');
  const hit = tabs.find((t) => t.match(p));
  return hit ? hit.key : '';
}

/** 全屏编辑页：路由 cacheName 以 Edit 结尾（新增 / 详情共用）；聊天室 / 汇报频道自带输入条，路由 meta.hideTabs 也隐藏 */
export function hidesBottomTabs(meta) {
  if (meta && meta.hideTabs) return true;
  const name = meta && meta.cacheName;
  return typeof name === 'string' && name.endsWith('Edit');
}

/** 窄屏下自带页头的页面（首页 / 客户 / 供应商 / 商品 / 报表中心 / 沟通 / 编程中心 / 我的 / 功能分组）：壳层顶栏与标签条让位 */
const OWN_HEADER = /^(\/|\/customers|\/suppliers|\/goods|\/reports|\/me|\/chat|\/chat\/report|\/chat\/dm\/[^/]+|\/smart\/code|\/m\/group\/[a-z_]+)\/?$/;
export function hasOwnHeader(path) {
  return OWN_HEADER.test(String(path || '/'));
}
