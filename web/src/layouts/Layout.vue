<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
import { installHotkeys } from '@/utils/hotkeys';
import { useTabsStore } from '@/stores/tabs';
import SideMenu from './components/SideMenu.vue';
import TopBar from './components/TopBar.vue';
import TabsBar from './components/TabsBar.vue';

const collapsed = ref(false);
const tabs = useTabsStore();
tabs.ensureHome();

// 全局快捷键（F1 新增 / F2 保存 / F5 刷新本标签数据 / Esc）；只在登录后的壳层里生效
let offHotkeys = null;
onMounted(() => (offHotkeys = installHotkeys()));
onBeforeUnmount(() => offHotkeys && offHotkeys());
</script>

<template>
  <div class="zz-layout">
    <SideMenu :collapsed="collapsed" />
    <div class="zz-main">
      <TopBar :collapsed="collapsed" @toggle="collapsed = !collapsed" />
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
