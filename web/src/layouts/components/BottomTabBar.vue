<script setup>
// 应用内底部 Tab（<1024，管家婆 iShop 同款）：首页 / 客户 / 商品 / 报表 / 沟通 / coder / 我的。放在 .zz-main 末尾（不盖内容），适配刘海屏安全区。
import { computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Goods, Grid, DataLine, User, Avatar, ChatDotRound, MagicStick } from '@element-plus/icons-vue';
import { BOTTOM_TABS, activeTab, hidesBottomTabs } from '../bottomTabs';
import { usePoll } from '@/composables/usePoll';
import { useChatStore } from '@/stores/chat';

const route = useRoute();
const router = useRouter();

const ICONS = { home: Grid, customer: User, goods: Goods, report: DataLine, chat: ChatDotRound, coder: MagicStick, me: Avatar };
const chat = useChatStore();
const badgeOf = (key) => (key === 'chat' && chat.total ? (chat.total > 99 ? '99+' : String(chat.total)) : '');
chat.refresh();
usePoll(() => chat.refresh(), 30000);
const items = computed(() => BOTTOM_TABS.map((t) => ({ ...t, icon: ICONS[t.key] })));
const active = computed(() => activeTab(route.path));
const hidden = computed(() => hidesBottomTabs(route.meta));

function go(t) {
  if (route.path === t.to) return;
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
      :class="{ 'is-active': active === t.key }"
      :data-tab="t.key"
      :aria-current="active === t.key ? 'page' : undefined"
      :title="t.label"
      @click="go(t)"
    >
      <el-icon class="zz-bt-ico"><component :is="t.icon" /></el-icon>
      <i v-if="badgeOf(t.key)" class="zz-bt-badge" data-tab-badge>{{ badgeOf(t.key) }}</i>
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
  color: var(--zz-m-gray, #8c8c8c);
  background: transparent;
  border: 0;
  border-radius: 2px;
  cursor: pointer;
  touch-action: manipulation;
  transition: background var(--zz-tap-feedback-ms) ease;
}
.zz-bt:active { background: var(--zz-tap-active-bg); }
.zz-bt { position: relative; }
.zz-bt-ico { font-size: 22px; }
.zz-bt-badge { position: absolute; top: var(--zz-space-4); left: 50%; margin-left: var(--zz-space-4); min-width: 16px; padding: 0 4px; font-size: var(--zz-fs-12); font-style: normal; line-height: 16px; text-align: center; color: #fff; background: var(--zz-danger); border-radius: 8px; }
.zz-bt-txt { font-size: var(--zz-fs-12); line-height: 1.2; }
.zz-bt.is-active { color: var(--zz-text); font-weight: 600; }
/* 手机横屏（视口矮）：不占竖向空间，列表至少露出 5 行；入口仍可走顶栏菜单 */
@media (max-width: 1023.98px) and (max-height: 520px) {
  .zz-bottomtabs { display: none; }
}
</style>
