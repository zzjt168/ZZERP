import { WRITE_PERM as SALE_WRITE } from '@/api/adapters/saleOrder';
import { House, Collection, ShoppingCart, Sell, Box, DataAnalysis, Setting } from '@element-plus/icons-vue';

/**
 * 菜单与路由的单一来源。
 * title：菜单文案；crumb：面包屑分组名；name：路由名，同时作为 keep-alive 组件名。
 * quick：高频模块的一级直达创建（侧栏右侧「+」）：to 为目标路由，perms 为任一即可，text 为提示文案。
 */
export const menuConfig = [
  { title: '首页', path: '/', name: 'Home', icon: House, affix: true },
  {
    title: '资料',
    crumb: '资料管理',
    icon: Collection,
    children: [
      { title: '商品', path: '/goods', name: 'Goods', quick: { to: { path: '/goods', query: { add: '1' } }, perms: ['erp.products.write', 'erp.archives.write'], text: '新增商品' } },
      { title: '客户', path: '/customers', name: 'Customers' },
      { title: '供应商', path: '/suppliers', name: 'Suppliers' },
    ],
  },
  {
    title: '采购',
    crumb: '采购管理',
    icon: ShoppingCart,
    children: [{ title: '进货订单', path: '/purchase/orders', name: 'PurchaseOrders' }],
  },
  {
    title: '销售',
    crumb: '销售管理',
    icon: Sell,
    children: [{ title: '销售订单', path: '/sales/orders', name: 'SalesOrders', quick: { to: '/sales/orders/new', perms: [SALE_WRITE], text: '新增销售订单' } }],
  },
  {
    title: '库存',
    crumb: '库存管理',
    icon: Box,
    children: [{ title: '库存查询', path: '/stock', name: 'Stock' }],
  },
  {
    title: '报表',
    crumb: '报表中心',
    icon: DataAnalysis,
    children: [{ title: '销售分析', path: '/reports/sales', name: 'ReportSales' }],
  },
  {
    title: '设置',
    crumb: '系统设置',
    icon: Setting,
    children: [{ title: '基础设置', path: '/settings', name: 'Settings' }],
  },
];

export function flatMenuItems() {
  const out = [];
  for (const m of menuConfig) {
    if (m.children) m.children.forEach((c) => out.push({ ...c, crumb: m.crumb }));
    else out.push({ ...m });
  }
  return out;
}

/** 按路由名取菜单项上的一级直达创建配置（首页卡片与侧栏「+」共用同一份目标 / 权限） */
export function quickOf(name) {
  return flatMenuItems().find((i) => i.name === name && i.quick)?.quick || null;
}

/** perms 为任一即可；未配 perms 视为放行 */
export function quickAllowed(quick, can) {
  return !!quick && (!quick.perms || quick.perms.some((p) => can(p)));
}
