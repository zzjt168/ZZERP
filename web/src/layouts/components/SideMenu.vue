<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ArrowRight, Back, Plus, Share } from '@element-plus/icons-vue';
import { itemKey, quickAllowed } from '@/config/menu';
import { useMenuStore } from '@/stores/menu';
import { useAuthStore } from '@/stores/auth';
import { LEGACY_URL } from '@/config/legacy';
import logo from '../../../../zezong/static/brand/zezong-logo.png';

const props = defineProps({ collapsed: Boolean, narrow: Boolean, open: Boolean });
const emit = defineEmits(['navigate']);
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const menuStore = useMenuStore();
const groups = computed(() => menuStore.groups);
const active = computed(() => route.meta.activeMenu || route.path);

// 同一个旧版面板可能挂在多个组里（如「收款单」在销售 / 财务），同路径多个菜单项：优先高亮用户刚点的那个，否则取第一个
const keyIndex = computed(() => {
  const map = new Map();
  for (const m of groups.value) {
    if (!m.columns) {
      map.set(m.path, [...(map.get(m.path) || []), `top/${m.id}`]);
      continue;
    }
    m.columns.forEach((c, ci) => c.items.forEach((i) => map.set(i.path, [...(map.get(i.path) || []), itemKey(m, ci, i)])));
  }
  return map;
});
const lastKey = ref('');
const activeKey = computed(() => {
  const keys = keyIndex.value.get(active.value) || [];
  return keys.includes(lastKey.value) ? lastKey.value : keys[0] || '';
});
const pathOfKey = computed(() => {
  const map = new Map();
  for (const [p, keys] of keyIndex.value) keys.forEach((k) => map.set(k, p));
  return map;
});
const onSelect = (key) => {
  lastKey.value = key;
  go(pathOfKey.value.get(key) || '/');
};
const go = (p) => {
  fly.value = null;
  router.push(p);
  emit('navigate');
};
const canQuick = (c) => quickAllowed(c.quick, auth.can);
const flyGo = (m, ci, c) => {
  lastKey.value = itemKey(m, ci, c);
  go(c.path);
};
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
const colsOf = (m) => (m.columns || []).filter((c) => c.items.length);
const FLY_MAX_W = 269;
const FLY_GAP = 8;
const flyStyle = computed(() => {
  if (!fly.value) return {};
  const w = Math.min(FLY_MAX_W, window.innerWidth - fly.value.left - FLY_GAP);
  return { left: `${fly.value.left}px`, top: `${fly.value.top}px`, width: `${w}px`, maxHeight: `${window.innerHeight - FLY_GAP * 2}px` };
});
const flyGroup = computed(() => (fly.value ? groups.value.find((m) => m.id === fly.value.id) : null));
async function toggleFly(m, e) {
  if (fly.value && fly.value.id === m.id) {
    fly.value = null;
    return;
  }
  const r = e.currentTarget.getBoundingClientRect();
  const left = side.value ? side.value.getBoundingClientRect().right : r.right;
  fly.value = { id: m.id, left, top: r.top };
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
    <nav v-if="narrow && menuStore.ready" class="zz-nav" aria-label="主菜单">
      <button
        v-for="m in groups"
        :key="m.id"
        type="button"
        class="zz-nav-item"
        :class="{ 'is-active': m.children ? groupActive(m) : active === m.path, 'is-open': fly && fly.id === m.id }"
        :aria-haspopup="m.children ? 'menu' : undefined"
        :aria-expanded="m.children ? !!(fly && fly.id === m.id) : undefined"
        @click="m.children ? toggleFly(m, $event) : go(m.path)"
      >
        <el-icon><component :is="m.icon" /></el-icon>
        <span class="zz-nav-text">{{ m.title }}</span>
        <el-icon v-if="m.children" class="zz-nav-caret"><ArrowRight /></el-icon>
      </button>
    </nav>
    <el-menu v-else-if="menuStore.ready" :default-active="activeKey" :collapse="collapsed" :collapse-transition="false" unique-opened @select="onSelect">
      <template v-for="m in groups" :key="m.id">
        <el-sub-menu v-if="m.columns" :index="m.id">
          <template #title>
            <el-icon><component :is="m.icon" /></el-icon>
            <span>{{ m.title }}</span>
          </template>
          <template v-for="(col, ci) in colsOf(m)" :key="ci">
            <el-menu-item-group :title="col.title" class="zz-menu-col">
              <el-menu-item v-for="c in col.items" :key="itemKey(m, ci, c)" :index="itemKey(m, ci, c)">
                <span class="zz-menu-text">{{ c.title }}</span>
                <button v-if="canQuick(c)" type="button" class="zz-menu-plus" :title="c.quick.text" :aria-label="c.quick.text" @click.stop="quick(c)">
                  <el-icon><Plus /></el-icon>
                </button>
              </el-menu-item>
            </el-menu-item-group>
          </template>
        </el-sub-menu>
        <el-menu-item v-else :index="`top/${m.id}`">
          <el-icon><component :is="m.icon" /></el-icon>
          <template #title>{{ m.title }}</template>
        </el-menu-item>
      </template>
    </el-menu>
    <div v-else class="zz-nav-pending" />
    <a class="zz-side-legacy" :href="LEGACY_URL" title="回到旧版网页端（登录状态通用）">
      <el-icon><Back /></el-icon>
      <span v-show="!collapsed">回到旧版</span>
    </a>
  </aside>
  <Teleport to="body">
    <div v-if="narrow && flyGroup" ref="flyEl" class="zz-fly" :style="flyStyle" role="menu" :aria-label="flyGroup.title">
      <div class="zz-fly-title"><el-icon><Share /></el-icon>{{ flyGroup.crumb || flyGroup.title }}</div>
      <template v-for="(col, ci) in colsOf(flyGroup)" :key="ci">
        <div v-if="col.title" class="zz-fly-col">{{ col.title }}</div>
        <div v-for="c in col.items" :key="itemKey(flyGroup, ci, c)" class="zz-fly-row" :class="{ 'is-active': itemKey(flyGroup, ci, c) === activeKey }">
          <button type="button" class="zz-fly-item zz-hit" role="menuitem" @click="flyGo(flyGroup, ci, c)">{{ c.title }}</button>
          <button v-if="canQuick(c)" type="button" class="zz-fly-add zz-hit" :aria-label="c.quick.text" @click="quick(c)">
            <el-icon><Plus /></el-icon>新增
          </button>
        </div>
      </template>
    </div>
  </Teleport>
</template>
