<script setup>
import { ref } from 'vue';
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
