import { createRouter, createWebHistory } from 'vue-router';
import { menuConfig, routeItems } from '@/config/menu';
import { ADJUST_KINDS, ARCHIVE_KINDS, CASH_KINDS, CATEGORY_KINDS, DOC_KINDS, OS_PAGES, READ_KINDS, REPORT_KINDS, RETURN_RATE_PAGE, SMART_BOARDS, STOCK_HISTORY_PAGE } from '@/config/kindsMeta';
import { adjustListView, archiveListView, cashListView, osSettingsView, smartBoardView, categoryListView, reportListView, docEditView, docListView, partnerListView, readListView, reconListView } from '@/views/docViews';
import LegacyStub from '@/views/legacyStub';
import { useAuthStore } from '@/stores/auth';
import { useTabsStore } from '@/stores/tabs';
import { useMenuStore } from '@/stores/menu';

// 已重写的 Vue 页（菜单项 view:true）；其余菜单项都是「新版壳内嵌旧版面板」，见 views/legacyStub.js + layouts/components/LegacyHost.vue
const realViews = {
  Goods: () => import('@/views/ProductList.vue'),
  SalesOrders: () => import('@/views/SaleOrderList.vue'),
  CustomerRecon: reconListView('CustomerRecon', 'customer'),
  SupplierRecon: reconListView('SupplierRecon', 'supplier'),
  OverdueArap: () => import('@/views/OverdueList.vue'),
  Customers: partnerListView('Customers', 'customer'),
  Suppliers: partnerListView('Suppliers', 'supplier'),
  Stock: () => import('@/views/StockList.vue'),
  Operators: () => import('@/views/OperatorList.vue'),
  Settings: () => import('@/views/SettingsView.vue'),
};

// 进货订单 / 进货单 / 进货退货单 / 销售单 / 销售退货单：共用开单列表与开单页（kind 见 DOC_KINDS）
const docKindIds = Object.keys(DOC_KINDS).filter((k) => k !== 'so');
for (const k of docKindIds.filter((x) => !DOC_KINDS[x].editOnly)) realViews[DOC_KINDS[k].routeName] = docListView(DOC_KINDS[k].routeName, k);
// 资金类单据（收款 / 付款 / 其他费用 / 其他收入 / 账户转款）共用 ReceiptList
for (const k of Object.keys(CASH_KINDS)) realViews[CASH_KINDS[k].routeName] = cashListView(CASH_KINDS[k].routeName, k);
// 库存业务单据：只读列表是 Vue 页，「+ 新增」仍是旧版内嵌面板（见 childRoutes）
for (const k of Object.keys(READ_KINDS)) realViews[READ_KINDS[k].routeName] = readListView(READ_KINDS[k].routeName, k);
// 档案类：一份配置驱动的列表 + 新增编辑弹窗
for (const k of Object.keys(ARCHIVE_KINDS)) realViews[ARCHIVE_KINDS[k].routeName] = archiveListView(ARCHIVE_KINDS[k].routeName, k);
// 报表类：一份配置驱动的只读报表页
for (const k of Object.keys(REPORT_KINDS)) realViews[REPORT_KINDS[k].routeName] = reportListView(REPORT_KINDS[k].routeName, k);
realViews[STOCK_HISTORY_PAGE.routeName] = () => import('@/views/StockHistory.vue');
realViews[RETURN_RATE_PAGE.routeName] = () => import('@/views/ReturnRateSettings.vue');
for (const k of Object.keys(ADJUST_KINDS)) realViews[ADJUST_KINDS[k].routeName] = adjustListView(ADJUST_KINDS[k].routeName, k);
for (const k of Object.keys(OS_PAGES)) realViews[OS_PAGES[k].routeName] = osSettingsView(OS_PAGES[k].routeName, k);
for (const k of Object.keys(SMART_BOARDS)) realViews[SMART_BOARDS[k].routeName] = smartBoardView(SMART_BOARDS[k].routeName, k);
Object.assign(realViews, {
  SmartTodo: () => import('@/views/SmartTodo.vue'),
  SmartReport: () => import('@/views/SmartReport.vue'),
  SmartCode: () => import('@/views/ProgrammingCenter.vue'),
  SmartAiOrder: () => import('@/views/AiOrder.vue'),
  SvcGuide: () => import('@/views/Onboarding.vue'),
  AbsorbGjp: () => import('@/views/AbsorbGjp.vue'),
  SealStamp: () => import('@/views/SealStamp.vue'),
  CostRecalc: () => import('@/views/CostRecalc.vue'),
  StockClosing: () => import('@/views/StockClosing.vue'),
  SystemBackup: () => import('@/views/SystemBackup.vue'),
  SystemInit: () => import('@/views/SystemInit.vue'),
  Overview: () => import('@/views/OverviewDashboard.vue'),
  AiSmartCenter: () => import('@/views/AiSmartCenter.vue'),
  AiCustomerHome: () => import('@/views/AiCustomerHome.vue'),
  EssenceRouter: () => import('@/views/smart/essence/EssenceRouter.vue'),
  AIGroupLeader: () => import('@/views/AIGroup/AIGroupLeader.vue'),
  AICustomerBusiness: () => import('@/views/AIGroup/AICustomerBusiness.vue'),
  AITaskCenter: () => import('@/views/AIGroup/AITaskCenter.vue'),
  AIAgentsCenter: () => import('@/views/AIGroup/AIAgentsCenter.vue'),
  AIFreefallCenter: () => import('@/views/AIGroup/AIFreefallCenter.vue'),
  AIRAGFlowCenter: () => import('@/views/AIGroup/AIRAGFlowCenter.vue'),
  AIMemoryCenter: () => import('@/views/AIGroup/AIMemoryCenter.vue'),
  AISkillsCenter: () => import('@/views/AIGroup/AISkillsCenter.vue'),
  AIAnalyticsCenter: () => import('@/views/AIGroup/AIAnalyticsCenter.vue'),
  AIProgrammingCenter: () => import('@/views/AIGroup/AIProgrammingCenter.vue'),
  AIGateCenter: () => import('@/views/AIGroup/AIGateCenter.vue'),
  AISystemMonitor: () => import('@/views/AIGroup/AISystemMonitor.vue'),
  ZZMarketing: () => import('@/views/ZZMarketing/ZZMarketing.vue'),
  CommercialTestingCenter: () => import('@/views/ZZMarketing/CommercialTestingCenter.vue'),
});
// 客户分类 / 供应商分类：树形列表
for (const k of Object.keys(CATEGORY_KINDS)) realViews[CATEGORY_KINDS[k].routeName] = categoryListView(CATEGORY_KINDS[k].routeName, k);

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

const docEditRoutes = docKindIds.flatMap((k) => {
  const K = DOC_KINDS[k];
  const cacheName = `${K.routeName}Edit`;
  const component = docEditView(cacheName, k);
  const base = K.listPath.slice(1);
  return [
    {
      path: `${base}/new`,
      name: `${K.routeName}New`,
      component,
      meta: { title: `新增${K.title}`, cacheName, activeMenu: K.listPath, crumbs: [K.group, K.title, '新增'] },
    },
    {
      path: `${base}/:id(\\d+)`,
      name: cacheName,
      component,
      meta: { title: (r) => `${K.title} #${r.params.id}`, cacheName, activeMenu: K.listPath, crumbs: [K.group, K.title, '详情'] },
    },
  ];
});

// 窄屏（管家婆 iShop 式）专用页：报表中心 / 我的 / 功能分组（首页四宫格与「我的」入口）。宽屏侧栏不指向它们，路径仍可直达
const mobileRoutes = [
  { path: 'reports', name: 'MobileReports', component: () => import('@/views/mobile/MobileReportCenter.vue'), meta: { title: '报表中心', cacheName: 'MobileReportCenter', crumbs: ['报表中心'] } },
  { path: 'me', name: 'MobileMe', component: () => import('@/views/mobile/MobileMe.vue'), meta: { title: '我的', cacheName: 'MobileMe', crumbs: ['我的'] } },
  { path: 'chat', name: 'ChatHome', component: () => import('@/views/chat/ChatHome.vue'), meta: { title: '沟通', cacheName: 'ChatHome', crumbs: ['沟通'] } },
  { path: 'chat/report', name: 'ChatReport', component: () => import('@/views/chat/ChatReport.vue'), meta: { title: '今日汇报', cacheName: 'ChatReport', hideTabs: true, crumbs: ['沟通', '今日汇报'] } },
  {
    path: 'chat/dm/:peer',
    name: 'ChatRoom',
    component: () => import('@/views/chat/ChatRoom.vue'),
    meta: { title: (r) => r.params.peer, cacheName: 'ChatRoom', hideTabs: true, crumbs: ['沟通'] },
  },
  {
    path: 'm/group/:id',
    name: 'MobileGroup',
    component: () => import('@/views/mobile/MobileGroup.vue'),
    meta: { title: (r) => (menuConfig.find((g) => g.id === r.params.id) || {}).title || '功能', cacheName: 'MobileGroup', crumbs: ['功能'] },
  },
];

function childRoutes() {
  const out = [];
  const home = menuConfig.find((m) => m.path === '/');
  out.push({
    path: '',
    name: home.name,
    component: () => import('@/views/HomeView.vue'),
    meta: { title: home.title, cacheName: home.name, affix: true, crumbs: [] },
  });
  for (const c of routeItems()) {
    if (c.path === '/') continue;
    const path = c.path.slice(1);
    const crumbs = [c.crumb, c.title].filter(Boolean);
    const isView = c.view && realViews[c.name];
    if (isView) {
      out.push({ path, name: c.name, component: realViews[c.name], meta: { title: c.title, cacheName: c.name, crumbs } });
    } else {
      out.push({ path, name: c.name, component: LegacyStub, meta: { title: c.title, legacy: { id: c.legacy }, crumbs } });
    }
    // 「+ 新增」仍是旧版内嵌面板的项（含只读列表已迁到 Vue、新建还留在旧版的库存业务单据）
    if (c.quick && c.quick.legacyNew) {
      out.push({
        path: `${path}/new`,
        name: `${c.name}New`,
        component: LegacyStub,
        meta: { title: `新增${c.title}`, legacy: { id: c.legacy, isNew: true }, activeMenu: c.path, crumbs: [...crumbs, '新增'] },
      });
    }
  }
  // AI智管专用路由必须在 mobileRoutes 之前，避免被动态路由 m/group/:id 拦截
  // 主路由：/ai/smart 指向 AiSmartCenter 统一首页（含16个Tab页）
  const aiSmartRoute = { path: '/ai/smart', name: 'AiSmartCenter', component: () => import('@/views/AiSmartCenter.vue'), meta: { title: 'AI智管', cacheName: 'AiSmartCenter', crumbs: ['AI智管'] } };
  // 备用路由：/m/group/ai_smart 指向 MobileGroup.vue（窄屏四宫格专用）
  const aiSmartGroupRoute = { path: '/m/group/ai_smart', name: 'MobileAiSmart', component: () => import('@/views/mobile/MobileGroup.vue'), meta: { title: 'AI智管', cacheName: 'MobileGroup', crumbs: ['AI智管'] } };
  return [...out, aiSmartRoute, aiSmartGroupRoute, ...mobileRoutes, ...saleOrderEditRoutes, ...docEditRoutes];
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

/** 守卫要等 /api/me 返回才放行，期间并行把目标路由的懒加载分包拉下来（原先是 me 回来后才开始下载，串行） */
function prefetchRoute(to) {
  for (const rec of to.matched) {
    const loader = rec.components && rec.components.default;
    if (typeof loader === 'function' && !rec.__zzWarmed) {
      rec.__zzWarmed = true;
      try {
        Promise.resolve(loader()).catch(() => {});
      } catch (_) {
        /* 预取失败不影响正常导航，真正导航时会再试并走 onError */
      }
    }
  }
}

router.beforeEach(async (to) => {
  const auth = useAuthStore();
  if (!to.meta.public && auth.loggedIn && !auth.verified) prefetchRoute(to);
  if (to.meta.public) {
    if (to.name === 'Login' && auth.loggedIn && (await auth.verify())) return { path: '/' };
    return true;
  }
  if (!auth.loggedIn || !(await auth.verify())) {
    useTabsStore().reset();
    useMenuStore().reset();
    return { name: 'Login', query: to.fullPath !== '/' ? { redirect: to.fullPath } : {} };
  }
  useMenuStore().load();
  return true;
});

// 新版部署后旧 hash 的分包会被清掉：已打开的页面 / 旧缓存再点进某页会 import 失败。刷新一次拿新 index 即可，10 秒内不重复刷。
router.onError((err, to) => {
  const msg = String((err && err.message) || err);
  if (!/dynamically imported module|Importing a module script failed|Loading chunk|Unable to preload/i.test(msg)) return;
  const KEY = 'zz_chunk_reload_at';
  const last = Number(sessionStorage.getItem(KEY) || 0);
  if (Date.now() - last < 10000) return;
  sessionStorage.setItem(KEY, String(Date.now()));
  window.location.assign(to && to.fullPath ? router.resolve(to.fullPath).href : window.location.href);
});

router.afterEach((to) => {
  useTabsStore().open(to);
});

export default router;
