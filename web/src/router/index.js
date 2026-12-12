import { createRouter, createWebHistory } from 'vue-router';
import { menuConfig } from '@/config/menu';
import { makePlaceholder } from '@/views/placeholder';
import { useAuthStore } from '@/stores/auth';
import { useTabsStore } from '@/stores/tabs';

// 已实现的真实页面；其余菜单项仍用占位页
const realViews = {
  Goods: () => import('@/views/ProductList.vue'),
};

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
  return out;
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
