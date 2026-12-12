<script setup>
import { ref } from 'vue';
import { useTabsStore } from '@/stores/tabs';
import SideMenu from './components/SideMenu.vue';
import TopBar from './components/TopBar.vue';
import TabsBar from './components/TabsBar.vue';

const collapsed = ref(false);
const tabs = useTabsStore();
tabs.ensureHome();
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
