<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { installHotkeys } from '@/utils/hotkeys';
import { useTabsStore } from '@/stores/tabs';
import { useIsWide } from '@/composables/useIsWide';
import SideMenu from './components/SideMenu.vue';
import TopBar from './components/TopBar.vue';
import TabsBar from './components/TabsBar.vue';
import LegacyHost from './components/LegacyHost.vue';
import BottomTabBar from './components/BottomTabBar.vue';
import { useRoute } from 'vue-router';
import { useMenuStore } from '@/stores/menu';
import { hasOwnHeader } from './bottomTabs';

const wide = useIsWide();
const collapsed = ref(false);
const drawer = ref(false);
const toggle = () => (wide.value ? (collapsed.value = !collapsed.value) : (drawer.value = !drawer.value));
const tabs = useTabsStore();
tabs.ensureHome();
const route = useRoute();
useMenuStore().load();
// 窄屏的五个 Tab 根页与功能分组页自带页头（管家婆 iShop 式）：壳层顶栏 / 标签条让位
const own = computed(() => !wide.value && hasOwnHeader(route.path));

// 全局快捷键（F1 新增 / F2 保存 / F5 刷新本标签数据 / Esc）；只在登录后的壳层里生效
let offHotkeys = null;
onMounted(() => (offHotkeys = installHotkeys()));
onBeforeUnmount(() => offHotkeys && offHotkeys());
</script>

<template>
  <div class="zz-layout">
    <div v-if="!wide && drawer" class="zz-side-mask" @click="drawer = false" />
    <SideMenu :collapsed="wide && collapsed" :narrow="!wide" :open="drawer" @navigate="drawer = false" />
    <div class="zz-main">
      <TopBar v-if="!own" :collapsed="wide ? collapsed : !drawer" @toggle="toggle" />
      <TabsBar v-if="!own" />
      <main class="zz-content" :class="{ 'is-legacy': !!route.meta.legacy, 'is-own': own }">
        <RouterView v-slot="{ Component, route: r }">
          <KeepAlive :include="tabs.cached">
            <component :is="Component" v-if="Component" :key="tabs.keyOf(r.path)" />
          </KeepAlive>
        </RouterView>
        <LegacyHost />
      </main>
      <BottomTabBar v-if="!wide" />
    </div>
  </div>
</template>
