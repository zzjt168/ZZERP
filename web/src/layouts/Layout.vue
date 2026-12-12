<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
import { installHotkeys } from '@/utils/hotkeys';
import { useTabsStore } from '@/stores/tabs';
import { useIsWide } from '@/composables/useIsWide';
import SideMenu from './components/SideMenu.vue';
import TopBar from './components/TopBar.vue';
import TabsBar from './components/TabsBar.vue';

const wide = useIsWide();
const collapsed = ref(false);
const drawer = ref(false);
const toggle = () => (wide.value ? (collapsed.value = !collapsed.value) : (drawer.value = !drawer.value));
const tabs = useTabsStore();
tabs.ensureHome();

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
      <TopBar :collapsed="wide ? collapsed : !drawer" @toggle="toggle" />
      <TabsBar />
      <main class="zz-content">
        <RouterView v-slot="{ Component, route: r }">
          <KeepAlive :include="tabs.cached">
            <component :is="Component" v-if="Component" :key="tabs.keyOf(r.path)" />
          </KeepAlive>
        </RouterView>
      </main>
    </div>
  </div>
</template>
