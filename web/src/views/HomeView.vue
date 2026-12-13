<script>
export default { name: 'Home' };
</script>

<script setup>
// 工作台：≥1024 高频模块卡片；<1024 是管家婆 iShop 式手机首页（MobileHome）。高频模块卡片，卡片内直接「新增」（不先跳列表）；「查看列表」是次要入口。
import { computed } from 'vue';
import { useRouter } from 'vue-router';
import { Plus } from '@element-plus/icons-vue';
import { quickAllowed, quickOf } from '@/config/menu';
import { useAuthStore } from '@/stores/auth';
import A2hsGuide from '@/components/A2hsGuide.vue';
import { useIsWide } from '@/composables/useIsWide';
import MobileHome from './mobile/MobileHome.vue';

const router = useRouter();
const wide = useIsWide();
const auth = useAuthStore();

const cards = computed(() =>
  [
    { key: 'so', title: '销售订单', desc: '开单、审核、弃审', name: 'SalesOrders', list: '/sales/orders', addText: '新增销售订单', deny: '您的岗位无销售开单权限' },
    { key: 'goods', title: '商品', desc: '商品资料、分类、价格', name: 'Goods', list: '/goods', addText: '新增商品', deny: '无商品建档权限' },
    { key: 'po', title: '进货订单', desc: '向供应商下单、审核、弃审', name: 'PurchaseOrders', list: '/purchase/orders', addText: '新增进货订单', deny: '您的岗位无进货开单权限' },
    { key: 'customer', title: '客户', desc: '客户资料、联系人、应收', name: 'Customers', list: '/customers', addText: '新增客户', deny: '无客户建档权限' },
    { key: 'receipt', title: '收款单', desc: '登记客户回款、审核', name: 'Receipts', list: '/receipts', addText: '新增收款单', deny: '您的岗位无财务开单权限' },
    { key: 'stock', title: '库存查询', desc: '按仓库查实际库存与可用库存', name: 'Stock', list: '/stock', addText: '', deny: '' },
  ].map((c) => {
    const q = quickOf(c.name);
    return { ...c, to: q && q.to, allowed: quickAllowed(q, auth.can) };
  }),
);
</script>

<template>
  <MobileHome v-if="!wide" />
  <div v-else class="zz-page home">
    <h2 class="zz-page-title">工作台</h2>
    <A2hsGuide />
    <div class="home-grid">
      <section v-for="c in cards" :key="c.key" class="home-card" :data-card="c.key">
        <div class="home-card-head">
          <span class="home-card-title">{{ c.title }}</span>
          <span class="home-card-desc">{{ c.desc }}</span>
        </div>
        <div class="home-card-ops">
          <el-tooltip v-if="c.addText" :content="c.deny" :disabled="c.allowed" placement="top">
            <span class="home-card-add-wrap">
              <el-button class="home-add" type="danger" :icon="Plus" :disabled="!c.allowed" @click="router.push(c.to)">{{ c.addText }}</el-button>
            </span>
          </el-tooltip>
          <el-button class="home-list" @click="router.push(c.list)">查看列表</el-button>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.home-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: var(--zz-space-16); }
.home-card { display: flex; flex-direction: column; gap: var(--zz-space-16); padding: var(--zz-space-16); background: #fff; border: 1px solid var(--zz-border); border-radius: 4px; }
.home-card-head { display: flex; flex-direction: column; gap: var(--zz-space-4); }
.home-card-title { font-size: var(--zz-fs-16); font-weight: 600; color: var(--zz-text); }
.home-card-desc { font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.home-card-ops { display: flex; align-items: center; gap: var(--zz-space-12); }
.home-card-add-wrap { flex: 2; display: flex; }
.home-add.el-button { flex: 1; min-width: 120px; height: max(var(--el-component-size-large, 40px), var(--zz-op-min)); font-size: var(--zz-fs-14); font-weight: 600; }
.home-list.el-button { flex: 1; height: max(var(--el-component-size-large, 40px), var(--zz-op-min)); }
@media (max-width: 1023.98px) {
  .home-grid { grid-template-columns: 1fr; gap: var(--zz-space-12); }
  .home-add.el-button,
  .home-list.el-button { height: var(--zz-tap-min); }
}
</style>
