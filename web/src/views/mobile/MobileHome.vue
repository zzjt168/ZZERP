<script>
export default { name: 'MobileHome' };
</script>

<script setup>
// 首页（窄屏，管家婆 iShop 首页同款）：搜索（功能 / 商品 / 客户）+ 扫码、今日实际销售金额大字 + 应收 / 数量、
// 进货 / 销售 / 库存 / 财务四宫格、快捷功能列表（最近一张单据金额 + 右侧红「+」直达开单）。
// 数据全部来自现有接口：概况 /api/erp/overview（今日销售、应收合计）、单据列表 /api/erp/docs（最近金额）；取不到的位置留空，不造数。
import { computed, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { Box, Camera, DataLine, Edit, Hide, MagicStick, Search, Sell, ShoppingCart, View, Wallet } from '@element-plus/icons-vue';
import A2hsGuide from '@/components/A2hsGuide.vue';
import CameraScanDialog from '@/components/list/CameraScanDialog.vue';
import MultiSelectSheet from '@/components/list/MultiSelectSheet.vue';
import MEntryList from '@/components/mobile/MEntryList.vue';
import { GROUP_GRID, ITEM_DESC, QUICK_POOL, QUICK_RECENT, QUICK_TITLE, indexItems, latestPosted, quickItems, searchFunctions } from '@/config/mobile';
import { quickAllowed } from '@/config/menu';
import { fetchOverview } from '@/api/systemTools';
import { fetchOrders } from '@/api/saleOrders';
import { fetchProducts } from '@/api/products';
import { useActivatedLoad } from '@/composables/useActivatedLoad';
import { useSideDrawer } from '@/composables/useSideDrawer';
import { useAuthStore } from '@/stores/auth';
import { useMenuStore } from '@/stores/menu';
import { loadFilter, saveFilter } from '@/utils/filterMemory';
import { fmtMoney } from '@/utils';
import { notifyError } from '@/utils/notify';

const router = useRouter();
const auth = useAuthStore();
const menu = useMenuStore();
const drawer = useSideDrawer();

const HIDE_KEY = 'zz:m-hide-amount';
const hidden = ref(localStorage.getItem(HIDE_KEY) === '1');
watch(hidden, (v) => localStorage.setItem(HIDE_KEY, v ? '1' : '0'));
const money = (n) => (hidden.value ? '****' : fmtMoney(n));

const overview = ref(null);
const recent = ref({});
const goodsTotal = ref(null);

async function loadOverview() {
  try {
    overview.value = await fetchOverview('month');
  } catch (_) {
    overview.value = null;
  }
}

const savedIds = ref((loadFilter(auth.user, 'mobile-quick') || {}).ids || []);
const quick = computed(() => quickItems(menu.groups, savedIds.value));

async function loadGoodsTotal() {
  if (!quick.value.some((it) => it.id === 'goods_list')) return;
  try {
    goodsTotal.value = (await fetchProducts({ page: 1, pageSize: 1 })).total;
  } catch (_) {
    goodsTotal.value = null;
  }
}

async function loadRecent() {
  loadGoodsTotal();
  const next = {};
  await Promise.all(
    quick.value
      .filter((it) => QUICK_RECENT[it.id])
      .map(async (it) => {
        try {
          const { rows } = await fetchOrders({ type: QUICK_RECENT[it.id].type, limit: 8 });
          const hit = latestPosted(rows);
          if (hit) next[it.id] = hit.totalAmt;
        } catch (_) {
          /* 无权限 / 离线：这一行不显示最近金额 */
        }
      }),
  );
  recent.value = next;
}

useActivatedLoad(async () => {
  await loadOverview();
  loadRecent();
});
watch(savedIds, loadRecent);

const GRID_ICONS = { purchase: ShoppingCart, sales: Sell, inventory: Box, finance: Wallet };
const grid = computed(() => GROUP_GRID.filter((g) => menu.groups.some((m) => m.id === g.id)).map((g) => ({ ...g, icon: GRID_ICONS[g.id] })));

function quickDesc(it, r, amt) {
  if (r) return amt != null ? `${r.label}：¥ ${hidden.value ? '****' : amt}` : '';
  if (it.id === 'goods_list') return goodsTotal.value != null ? `您的商品总数:${goodsTotal.value}` : '';
  return ITEM_DESC[it.id] || '';
}

const sections = computed(() => [
  {
    title: '',
    items: quick.value.map((it) => {
      const r = QUICK_RECENT[it.id];
      const amt = recent.value[it.id];
      return {
        key: it.id,
        title: it.title,
        desc: quickDesc(it, r, amt),
        path: it.path,
        quick: it.quick,
        plus: it.quick ? { disabled: !quickAllowed(it.quick, auth.can), tip: it.quick.text } : null,
      };
    }),
  },
]);

function plus(it) {
  if (it.plus && it.plus.disabled) return notifyError(new Error('您的岗位无此项新增权限'));
  router.push(it.quick.to);
}

// 搜索：功能（菜单项标题）即时下拉；回车 / 点「搜商品」「搜客户」带关键字进列表
const kw = ref('');
const results = computed(() => searchFunctions(menu.groups, kw.value, 8));
function searchIn(path) {
  const q = kw.value.trim();
  if (!q) return;
  router.push({ path, query: { q } });
  kw.value = '';
}
const pick = (it) => {
  kw.value = '';
  router.push(it.path);
};

const scanOpen = ref(false);
const onScan = (code) => {
  scanOpen.value = false;
  router.push({ path: '/goods', query: { q: code } });
};

const editOpen = ref(false);
const editOptions = computed(() => {
  const idx = indexItems(menu.groups);
  return QUICK_POOL.map((id) => idx.get(id)).filter(Boolean).map((it) => ({ value: it.id, label: QUICK_TITLE[it.id] || it.title }));
});
function saveQuick(ids) {
  savedIds.value = ids;
  saveFilter(auth.user, 'mobile-quick', { ids });
}

const aiItem = computed(() => indexItems(menu.groups).get('smart_advisor'));
const msgItem = computed(() => indexItems(menu.groups).get('smart_msg'));
</script>

<template>
  <div class="m-page mh" data-m-page="home">
    <header class="mh-top">
      <button type="button" class="m-icon-btn" aria-label="菜单" data-mh-menu @click="drawer.show()"><svg class="mh-bars" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M4 6.5h16M4 12h16M4 17.5h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" /></svg></button>
      <h1 class="mh-title">ZZERP</h1>
      <button type="button" class="m-icon-btn" aria-label="扫码" data-mh-scan @click="scanOpen = true"><el-icon><Camera /></el-icon></button>
      <label class="m-search">
        <el-icon><Search /></el-icon>
        <input v-model="kw" type="search" enterkeyhint="search" placeholder="找商品、客户、功能" data-mh-search @keyup.enter="searchIn('/goods')" />
      </label>
      <div class="mh-ai">
        <button v-if="aiItem" type="button" data-mh-ai @click="router.push(aiItem.path)"><el-icon><MagicStick /></el-icon>AI智管</button>
        <button v-if="msgItem" type="button" @click="router.push(msgItem.path)">信息</button>
      </div>
    </header>

    <div class="m-scroll">
      <div v-if="kw.trim()" class="mh-results" data-mh-results>
        <button v-for="it in results" :key="it.path" type="button" class="mh-res" @click="pick(it)">
          <b>{{ it.title }}</b><span>{{ it.groupTitle }}</span>
        </button>
        <button type="button" class="mh-res is-data" @click="searchIn('/goods')"><b>搜商品「{{ kw.trim() }}」</b></button>
        <button type="button" class="mh-res is-data" @click="searchIn('/customers')"><b>搜客户「{{ kw.trim() }}」</b></button>
      </div>

      <A2hsGuide />

      <section class="mh-hero" data-mh-hero>
        <div class="mh-hero-head">
          <span>今日实际销售金额</span>
          <button type="button" class="mh-eye" :aria-label="hidden ? '显示金额' : '隐藏金额'" @click="hidden = !hidden"><el-icon><component :is="hidden ? Hide : View" /></el-icon></button>
          <button v-if="indexItems(menu.groups).has('overview')" type="button" class="mh-custom" @click="router.push('/overview')"><el-icon><DataLine /></el-icon>经营概况</button>
        </div>
        <div class="mh-amt" data-mh-amt><small>¥</small> {{ overview ? money(overview.today.amt) : '--' }}</div>
        <div class="mh-hero-sub">
          <span>应收 {{ overview ? money(overview.arTotal) : '--' }}</span>
          <span>实际销售数量 {{ overview ? (hidden ? '****' : overview.today.qty) : '--' }}</span>
        </div>
      </section>

      <nav class="mh-grid" data-mh-grid>
        <button v-for="g in grid" :key="g.id" type="button" :data-grid="g.id" @click="router.push(`/m/group/${g.id}`)">
          <el-icon><component :is="g.icon" /></el-icon>
          <span>{{ g.label }}</span>
        </button>
      </nav>

      <div class="mh-quick-head">
        <h2>快捷功能</h2>
        <button type="button" data-mh-edit @click="editOpen = true"><el-icon><Edit /></el-icon>编辑</button>
      </div>
      <MEntryList class="mh-quick" :sections="sections" @go="(it) => router.push(it.path)" @plus="plus" />
    </div>

    <CameraScanDialog v-model="scanOpen" @scan="onScan" />
    <MultiSelectSheet v-model="editOpen" title="编辑快捷功能" :options="editOptions" :selected="quick.map((i) => i.id)" @confirm="saveQuick" />
  </div>
</template>

<style scoped>
.mh { background: #f5f5f5; }
.mh-top { flex-shrink: 0; display: flex; align-items: center; gap: var(--zz-space-4); padding: var(--zz-space-8) var(--zz-space-8); background: #fff; }
.mh-top .m-icon-btn { width: 36px; }
.mh-top .mh-title { flex: 1; text-align: center; margin: 0; font-size: var(--zz-fs-16); font-weight: bold; color: #000; }
.mh-top .m-search { gap: var(--zz-space-4); padding: 0 var(--zz-space-8); }
.mh-ai { flex-shrink: 0; display: flex; align-items: center; gap: 2px; padding: 2px 6px; border: 1px solid var(--zz-border); border-radius: 18px; }
.mh-ai button { display: inline-flex; align-items: center; gap: 2px; min-height: 36px; padding: 0 6px; font: inherit; font-size: var(--zz-fs-12); color: var(--zz-text); background: transparent; border: 0; cursor: pointer; touch-action: manipulation; }
.mh-ai button:active { background: var(--zz-tap-active-bg); }
.mh-results { background: #fff; border-bottom: 1px solid var(--zz-border); }
.mh-res { display: flex; align-items: center; justify-content: space-between; width: 100%; min-height: 44px; padding: 0 var(--zz-space-16); font: inherit; font-size: var(--zz-fs-14); text-align: left; background: #fff; border: 0; border-top: 1px solid #f0f0f0; cursor: pointer; touch-action: manipulation; }
.mh-res:active { background: var(--zz-tap-active-bg); }
.mh-res b { font-weight: 400; color: var(--zz-text); }
.mh-res span { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.mh-res.is-data b { color: var(--zz-m-accent); }

.mh-hero { padding: var(--zz-space-12) var(--zz-space-16) var(--zz-space-16); color: #fff; background: var(--zz-m-hero); }
.mh-hero-head { display: flex; align-items: center; gap: var(--zz-space-8); font-size: var(--zz-fs-12); opacity: 0.95; }
.mh-eye, .mh-custom { display: inline-flex; align-items: center; gap: 2px; min-height: 36px; min-width: 36px; justify-content: center; padding: 0 4px; font: inherit; font-size: var(--zz-fs-12); color: #fff; background: transparent; border: 0; cursor: pointer; touch-action: manipulation; }
.mh-custom { margin-left: auto; }
.mh-amt { margin-top: 2px; font-size: 32px; font-weight: 600; line-height: 1.3; font-variant-numeric: tabular-nums; }
.mh-amt small { font-size: 22px; font-weight: 400; }
.mh-hero-sub { display: flex; justify-content: space-between; margin-top: var(--zz-space-12); padding-top: var(--zz-space-12); font-size: var(--zz-fs-14); border-top: 1px solid rgba(255, 255, 255, 0.3); font-variant-numeric: tabular-nums; }

.mh-grid { display: grid; grid-template-columns: repeat(4, 1fr); padding: var(--zz-space-12) 0; background: #fff; }
.mh-grid button { display: flex; flex-direction: column; align-items: center; gap: 6px; min-height: 64px; font: inherit; font-size: var(--zz-fs-14); color: var(--zz-text); background: transparent; border: 0; cursor: pointer; touch-action: manipulation; }
.mh-grid button:active { background: var(--zz-tap-active-bg); }
.mh-grid .el-icon { font-size: 30px; color: var(--zz-m-accent); }

.mh-quick-head { display: flex; align-items: center; justify-content: space-between; padding: 0 var(--zz-space-16); margin-top: var(--zz-space-8); background: #fff; }
.mh-quick-head h2 { margin: 0; line-height: 44px; font-size: var(--zz-fs-14); font-weight: 600; }
.mh-quick-head button { display: inline-flex; align-items: center; gap: 2px; min-height: 40px; padding: 0 4px; font: inherit; font-size: var(--zz-fs-14); color: var(--zz-danger); background: transparent; border: 0; cursor: pointer; touch-action: manipulation; }
.mh-quick { padding: var(--zz-space-8) var(--zz-space-12) var(--zz-space-16); background: #f5f5f5; }
.mh-quick :deep(.m-entry) { margin-bottom: var(--zz-space-8); border: 1px solid #ececec; border-radius: 4px; overflow: hidden; }
.mh-quick :deep(.m-entry-main) { min-height: 60px; }
.mh-quick :deep(.m-entry-plus) { width: 64px; font-size: 24px; }
</style>
