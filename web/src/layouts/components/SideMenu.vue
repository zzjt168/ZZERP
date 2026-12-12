<script setup>
import { computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Back, Plus } from '@element-plus/icons-vue';
import { menuConfig, quickAllowed } from '@/config/menu';
import { useAuthStore } from '@/stores/auth';
import { LEGACY_URL } from '@/config/legacy';
import logo from '../../../../zezong/static/brand/zezong-logo.png';

defineProps({ collapsed: Boolean, narrow: Boolean, open: Boolean });
const emit = defineEmits(['navigate']);
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const active = computed(() => route.meta.activeMenu || route.path);
const go = (p) => {
  router.push(p);
  emit('navigate');
};
const canQuick = (c) => quickAllowed(c.quick, auth.can);
const quick = (c) => {
  router.push(c.quick.to);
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
          <el-menu-item v-for="c in m.children" :key="c.path" :index="c.path">
            <span class="zz-menu-text">{{ c.title }}</span>
            <button v-if="canQuick(c)" type="button" class="zz-menu-plus" :title="c.quick.text" :aria-label="c.quick.text" @click.stop="quick(c)">
              <el-icon><Plus /></el-icon>
            </button>
          </el-menu-item>
        </el-sub-menu>
        <el-menu-item v-else :index="m.path">
          <el-icon><component :is="m.icon" /></el-icon>
          <template #title>{{ m.title }}</template>
        </el-menu-item>
      </template>
    </el-menu>
    <a class="zz-side-legacy" :href="LEGACY_URL" title="回到旧版网页端（登录状态通用）">
      <el-icon><Back /></el-icon>
      <span v-show="!collapsed">回到旧版</span>
    </a>
  </aside>
</template>
