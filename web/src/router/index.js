import { createRouter, createWebHistory } from 'vue-router';
import { menuConfig } from '@/config/menu';
import { makePlaceholder } from '@/views/placeholder';
import { useAuthStore } from '@/stores/auth';
import { useTabsStore } from '@/stores/tabs';

// 已实现的真实页面；其余菜单项仍用占位页
const realViews = {
  Goods: () => import('@/views/ProductList.vue'),
  SalesOrders: () => import('@/views/SaleOrderList.vue'),
  Settings: () => import('@/views/SettingsView.vue'),
};

// 不在菜单里的详情/编辑页：每张单据一个标签（path 即标签 key），共用组件名 SaleOrderEdit 作 keep-alive 缓存
const saleOrderEditRoutes = [
  {
    path: 'sales/orders/new',
    name: 'SalesOrderNew',
    component: () => import('@/views/SaleOrderEdit.vue'),
    meta: { title: '新增销售订单', cacheName: 'SaleOrderEdit', activeMenu: '/sales/orders', crumbs: ['销售管理', '销售订单', '新增'] },
  },
  {
    path: 'sales/orders/:id(\\d+)',
    name: 'SalesOrderEdit',
    component: () => import('@/views/SaleOrderEdit.vue'),
    meta: {
      title: (r) => `销售订单 #${r.params.id}`,
      cacheName: 'SaleOrderEdit',
      activeMenu: '/sales/orders',
      crumbs: ['销售管理', '销售订单', '详情'],
    },
  },
];

function childRoutes() {
  const out = [];
  for (const m of menuConfig) {
    if (m.path === '/') {
      out.push({
        path: '',
        name: m.name,
        component: () => import('@/views/HomeView.vue'),
        meta: { title: m.title, cacheName: m.name, affix: true, crumbs: [] },
      });
      continue;
    }
    for (const c of m.children || []) {
      out.push({
        path: c.path.slice(1),
        name: c.name,
        component: realViews[c.name] || makePlaceholder(c.name, c.title),
        meta: { title: c.title, cacheName: c.name, crumbs: [m.crumb, c.title] },
      });
    }
  }
  return [...out, ...saleOrderEditRoutes];
}

const routes = [
  { path: '/login', name: 'Login', component: () => import('@/views/LoginView.vue'), meta: { public: true } },
  { path: '/', component: () => import('@/layouts/Layout.vue'), children: childRoutes() },
  { path: '/:pathMatch(.*)*', redirect: '/' },
];

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
});

router.beforeEach(async (to) => {
  const auth = useAuthStore();
  if (to.meta.public) {
    if (to.name === 'Login' && auth.loggedIn && (await auth.verify())) return { path: '/' };
    return true;
  }
  if (!auth.loggedIn || !(await auth.verify())) {
    useTabsStore().reset();
    return { name: 'Login', query: to.fullPath !== '/' ? { redirect: to.fullPath } : {} };
  }
  return true;
});

router.afterEach((to) => {
  useTabsStore().open(to);
});

export default router;
