<script setup>
import { computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ArrowLeft, Fold, Expand, User, SwitchButton } from '@element-plus/icons-vue';
import FontSizeSwitch from '@/components/FontSizeSwitch.vue';
import { useAuthStore } from '@/stores/auth';
import { useTabsStore } from '@/stores/tabs';
import { useMenuStore } from '@/stores/menu';

defineProps({ collapsed: Boolean });
defineEmits(['toggle']);

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const tabs = useTabsStore();

const crumbs = computed(() => {
  const list = [{ text: '首页', to: '/' }];
  (route.meta.crumbs || []).forEach((c) => list.push({ text: c, to: null }));
  return list;
});

// 窄屏才显示的返回钮（五个 Tab 根页自带页头，这里只服务二级页：列表 / 报表 / 开单）
const goBack = () => (window.history.length > 1 ? router.back() : router.push('/'));

function logout() {
  auth.clear();
  tabs.reset();
  useMenuStore().reset();
  router.replace({ name: 'Login' });
}
</script>

<template>
  <header class="zz-topbar">
    <button type="button" class="zz-back" aria-label="返回" data-topbar-back @click="goBack"><el-icon><ArrowLeft /></el-icon></button>
    <el-icon class="zz-fold" :title="collapsed ? '展开侧栏' : '收起侧栏'" @click="$emit('toggle')">
      <component :is="collapsed ? Expand : Fold" />
    </el-icon>
    <el-breadcrumb separator=">">
      <el-breadcrumb-item v-for="(c, i) in crumbs" :key="i" :to="c.to && i < crumbs.length - 1 ? c.to : undefined">
        {{ c.text }}
      </el-breadcrumb-item>
    </el-breadcrumb>
    <span class="spacer" />
    <FontSizeSwitch />
    <span class="zz-user">
      <el-icon><User /></el-icon>
      <span>{{ auth.user }}</span>
      <span v-if="auth.dept" class="dept">{{ auth.dept }}</span>
    </span>
    <el-button size="small" :icon="SwitchButton" @click="logout">退出</el-button>
  </header>
</template>
