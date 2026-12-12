<script setup>
import { reactive } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Close } from '@element-plus/icons-vue';
import { useTabsStore } from '@/stores/tabs';

const route = useRoute();
const router = useRouter();
const tabs = useTabsStore();

const ctx = reactive({ show: false, x: 0, y: 0, path: '' });

async function onClose(path) {
  if (!(await tabs.canClose(path))) return;
  const next = tabs.close(path, route.path);
  if (next) router.push(next);
}

function showCtx(e, tab) {
  ctx.show = true;
  ctx.x = e.clientX;
  ctx.y = e.clientY;
  ctx.path = tab.path;
  const off = () => {
    ctx.show = false;
    window.removeEventListener('click', off);
  };
  window.addEventListener('click', off);
}

async function refresh() {
  if (ctx.path !== route.path) await router.push(ctx.path);
  tabs.refresh(ctx.path);
}

function closeOthers() {
  tabs.closeOthers(ctx.path);
  if (route.path !== ctx.path) router.push(ctx.path);
}
</script>

<template>
  <div class="zz-tabs">
    <div
      v-for="t in tabs.tabs"
      :key="t.path"
      class="zz-tab"
      :class="{ 'is-active': t.path === route.path }"
      @click="router.push(t.path)"
      @contextmenu.prevent="showCtx($event, t)"
    >
      <span>{{ t.title }}</span>
      <el-icon v-if="!t.affix" class="x" @click.stop="onClose(t.path)"><Close /></el-icon>
    </div>
  </div>
  <Teleport to="body">
    <div v-if="ctx.show" class="zz-ctx" :style="{ left: ctx.x + 'px', top: ctx.y + 'px' }">
      <div @click="refresh">刷新</div>
      <div @click="closeOthers">关闭其他</div>
    </div>
  </Teleport>
</template>
