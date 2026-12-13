<script>
export default { name: 'MobileReportCenter' };
</script>

<script setup>
// 报表中心（窄屏）：经营概况 / 进货 / 销售 / 库存 / 财务，每行图标 + 标题 + 一句说明 + 右箭头；点进现有报表页。
// 项来自岗位裁剪后的菜单（无权限的报表不出现），末尾「全部报表」进完整分组页。
import { computed } from 'vue';
import { useRouter } from 'vue-router';
import { Box, DataAnalysis, Monitor, Sell, ShoppingCart, Wallet } from '@element-plus/icons-vue';
import MEntryList from '@/components/mobile/MEntryList.vue';
import MHead from '@/components/mobile/MHead.vue';
import { reportSections } from '@/config/mobile';
import { useMenuStore } from '@/stores/menu';

const router = useRouter();
const menu = useMenuStore();
const ICONS = { '': Monitor, 进货: ShoppingCart, 销售: Sell, 库存: Box, 财务: Wallet };

const sections = computed(() => {
  const list = reportSections(menu.groups).map((s) => ({
    title: s.title,
    icon: ICONS[s.title] || DataAnalysis,
    items: s.items.map((it) => ({ key: `${s.title}/${it.id}`, title: it.id === 'overview' ? '经营概况' : it.title, desc: it.desc, path: it.path })),
  }));
  const more = { title: '更多', icon: DataAnalysis, items: [{ key: 'all', title: '全部报表', desc: '进货、销售、库存、财务、业务报表完整列表', path: '/m/group/reports' }] };
  return menu.groups.some((g) => g.id === 'reports') ? [...list, more] : list;
});
</script>

<template>
  <div class="m-page" data-m-page="reports">
    <MHead title="报表中心" />
    <div class="m-scroll">
      <MEntryList :sections="sections" @go="(it) => router.push(it.path)" />
    </div>
  </div>
</template>
