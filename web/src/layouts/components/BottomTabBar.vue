<script setup>
// 应用内底部 Tab（<1024）：工作台 / 开单 / 查库存 / 我的。放在 .zz-main 末尾（不盖内容），适配刘海屏安全区。
import { computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Box, Edit, House, User } from '@element-plus/icons-vue';
import { quickAllowed, quickOf } from '@/config/menu';
import { useAuthStore } from '@/stores/auth';
import { BOTTOM_TABS, activeTab, hidesBottomTabs } from '../bottomTabs';

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const ICONS = { home: House, bill: Edit, stock: Box, me: User };
const billQuick = computed(() => quickOf('SalesOrders'));
const billAllowed = computed(() => quickAllowed(billQuick.value, auth.can));

const items = computed(() =>
  BOTTOM_TABS.map((t) => ({
    ...t,
    to: t.key === 'bill' && billQuick.value ? billQuick.value.to : t.to,
    disabled: t.key === 'bill' && !billAllowed.value,
    icon: ICONS[t.key],
  })),
);
const active = computed(() => activeTab(route.path));
const hidden = computed(() => hidesBottomTabs(route.meta));

function go(t) {
  if (t.disabled || route.path === t.to) return;
  router.push(t.to);
}
</script>

<template>
  <nav v-if="!hidden" class="zz-bottomtabs" aria-label="底部导航">
    <button
      v-for="t in items"
      :key="t.key"
      type="button"
      class="zz-bt"
      :class="{ 'is-active': active === t.key, 'is-disabled': t.disabled }"
      :data-tab="t.key"
      :aria-current="active === t.key ? 'page' : undefined"
      :aria-disabled="t.disabled || undefined"
      :title="t.disabled ? '您的岗位无销售开单权限' : t.label"
      @click="go(t)"
    >
      <el-icon class="zz-bt-ico"><component :is="t.icon" /></el-icon>
      <span class="zz-bt-txt">{{ t.label }}</span>
    </button>
  </nav>
</template>

<style scoped>
.zz-bottomtabs {
  flex-shrink: 0;
  display: flex;
  gap: var(--zz-op-gap);
  padding: var(--zz-space-4) var(--zz-space-8) calc(var(--zz-space-4) + env(safe-area-inset-bottom));
  background: #fff;
  border-top: 1px solid var(--zz-border);
}
.zz-bt {
  flex: 1;
  min-width: 0;
  min-height: 52px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  padding: 0;
  font: inherit;
  color: var(--zz-text-secondary);
  background: transparent;
  border: 0;
  border-radius: 2px;
  cursor: pointer;
  touch-action: manipulation;
  transition: background var(--zz-tap-feedback-ms) ease;
}
.zz-bt:active { background: var(--zz-tap-active-bg); }
.zz-bt-ico { font-size: 22px; }
.zz-bt-txt { font-size: var(--zz-fs-12); line-height: 1.2; }
.zz-bt.is-active { color: var(--zz-primary); font-weight: 600; }
.zz-bt.is-disabled { color: #c0c4cc; cursor: not-allowed; }
/* 手机横屏（视口矮）：不占竖向空间，列表至少露出 5 行；入口仍可走顶栏菜单 */
@media (max-width: 1023.98px) and (max-height: 520px) {
  .zz-bottomtabs { display: none; }
}
</style>
