<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ArrowRight, Back, Plus, Share } from '@element-plus/icons-vue';
import { menuConfig, quickAllowed } from '@/config/menu';
import { useAuthStore } from '@/stores/auth';
import { LEGACY_URL } from '@/config/legacy';
import logo from '../../../../zezong/static/brand/zezong-logo.png';

const props = defineProps({ collapsed: Boolean, narrow: Boolean, open: Boolean });
const emit = defineEmits(['navigate']);
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const active = computed(() => route.meta.activeMenu || route.path);
const go = (p) => {
  fly.value = null;
  router.push(p);
  emit('navigate');
};
const canQuick = (c) => quickAllowed(c.quick, auth.can);
const quick = (c) => {
  fly.value = null;
  router.push(c.quick.to);
  emit('navigate');
};

// 窄屏（<1024）子菜单：管家婆手机同款右侧弹层——点一级项，在侧栏右边弹出白卡片（标题 + 子项行 + 红色「+ 新增」），
// 卡片挂 body（侧栏抽屉有 transform / overflow，装不下）；点卡片外任意处收起。桌面保持手风琴不变。
const side = ref(null);
const flyEl = ref(null);
const fly = ref(null);
const groupActive = (m) => (m.children || []).some((c) => c.path === active.value);
const FLY_MAX_W = 269;
const FLY_GAP = 8;
const flyStyle = computed(() => {
  if (!fly.value) return {};
  const w = Math.min(FLY_MAX_W, window.innerWidth - fly.value.left - FLY_GAP);
  return { left: `${fly.value.left}px`, top: `${fly.value.top}px`, width: `${w}px`, maxHeight: `${window.innerHeight - FLY_GAP * 2}px` };
});
const flyGroup = computed(() => (fly.value ? menuConfig.find((m) => m.title === fly.value.title) : null));
async function toggleFly(m, e) {
  if (fly.value && fly.value.title === m.title) {
    fly.value = null;
    return;
  }
  const r = e.currentTarget.getBoundingClientRect();
  const left = side.value ? side.value.getBoundingClientRect().right : r.right;
  fly.value = { title: m.title, left, top: r.top };
  await nextTick();
  // 超出视口底部就整体上移，保证卡片完整可见
  if (flyEl.value) {
    const h = flyEl.value.getBoundingClientRect().height;
    const top = Math.max(FLY_GAP, Math.min(r.top, window.innerHeight - h - FLY_GAP));
    fly.value = { ...fly.value, top };
  }
}
const onDocDown = (e) => {
  if (!fly.value) return;
  const t = e.target;
  if (flyEl.value && flyEl.value.contains(t)) return;
  if (t.closest && t.closest('.zz-nav-item')) return;
  fly.value = null;
};
onMounted(() => document.addEventListener('pointerdown', onDocDown, true));
onBeforeUnmount(() => document.removeEventListener('pointerdown', onDocDown, true));
watch(() => props.open, (o) => !o && (fly.value = null));
watch(() => props.narrow, () => (fly.value = null));
</script>

<template>
  <aside ref="side" class="zz-side" :class="{ 'is-collapsed': collapsed, 'is-drawer': narrow, 'is-open': narrow && open }">
    <div class="zz-logo">
      <img :src="logo" alt="泽众" />
      <span v-show="!collapsed">泽众智管</span>
    </div>
    <nav v-if="narrow" class="zz-nav" aria-label="主菜单">
      <button
        v-for="m in menuConfig"
        :key="m.title"
        type="button"
        class="zz-nav-item"
        :class="{ 'is-active': m.children ? groupActive(m) : active === m.path, 'is-open': fly && fly.title === m.title }"
        :aria-haspopup="m.children ? 'menu' : undefined"
        :aria-expanded="m.children ? !!(fly && fly.title === m.title) : undefined"
        @click="m.children ? toggleFly(m, $event) : go(m.path)"
      >
        <el-icon><component :is="m.icon" /></el-icon>
        <span class="zz-nav-text">{{ m.title }}</span>
        <el-icon v-if="m.children" class="zz-nav-caret"><ArrowRight /></el-icon>
      </button>
    </nav>
    <el-menu v-else :default-active="active" :collapse="collapsed" :collapse-transition="false" unique-opened @select="go">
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
  <Teleport to="body">
    <div v-if="narrow && flyGroup" ref="flyEl" class="zz-fly" :style="flyStyle" role="menu" :aria-label="flyGroup.title">
      <div class="zz-fly-title"><el-icon><Share /></el-icon>{{ flyGroup.crumb || flyGroup.title }}</div>
      <div v-for="c in flyGroup.children" :key="c.path" class="zz-fly-row" :class="{ 'is-active': c.path === active }">
        <button type="button" class="zz-fly-item zz-hit" role="menuitem" @click="go(c.path)">{{ c.title }}</button>
        <button v-if="canQuick(c)" type="button" class="zz-fly-add zz-hit" :aria-label="c.quick.text" @click="quick(c)">
          <el-icon><Plus /></el-icon>新增
        </button>
      </div>
    </div>
  </Teleport>
</template>
