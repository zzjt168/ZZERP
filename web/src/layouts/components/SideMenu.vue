<script setup>
import { computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { menuConfig } from '@/config/menu';
import logo from '../../../../zezong/static/brand/zezong-logo.png';

defineProps({ collapsed: Boolean, narrow: Boolean, open: Boolean });
const emit = defineEmits(['navigate']);
const route = useRoute();
const router = useRouter();
const active = computed(() => route.meta.activeMenu || route.path);
const go = (p) => {
  router.push(p);
  emit('navigate');
};
</script>

<template>
  <aside class="zz-side" :class="{ 'is-collapsed': collapsed, 'is-drawer': narrow, 'is-open': narrow && open }">
    <div class="zz-logo">
      <img :src="logo" alt="泽众" />
      <span v-show="!collapsed">泽众智管</span>
    </div>
    <el-menu :default-active="active" :collapse="collapsed" :collapse-transition="false" unique-opened @select="go">
      <template v-for="m in menuConfig" :key="m.title">
        <el-sub-menu v-if="m.children" :index="m.title">
          <template #title>
            <el-icon><component :is="m.icon" /></el-icon>
            <span>{{ m.title }}</span>
          </template>
          <el-menu-item v-for="c in m.children" :key="c.path" :index="c.path">{{ c.title }}</el-menu-item>
        </el-sub-menu>
        <el-menu-item v-else :index="m.path">
          <el-icon><component :is="m.icon" /></el-icon>
          <template #title>{{ m.title }}</template>
        </el-menu-item>
      </template>
    </el-menu>
  </aside>
</template>
