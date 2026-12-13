<script setup>
// 窄屏入口列表（管家婆「报表中心 / 我的」同款）：灰色分组带 + 行（图标 / 标题 / 一句说明 / 右箭头；有 plus 时右侧红色「+」）。
// 只负责渲染与抛事件，跳转由页面决定。
import { ArrowRight, Plus } from '@element-plus/icons-vue';

defineProps({
  /** [{ title, icon?（该组行的默认图标）, items: [{ key, title, desc?, icon?, plus?: { disabled?, tip? } }] }]；title 为空不出分组带 */
  sections: { type: Array, default: () => [] },
  /** 行图标缺省时用的组件 */
  fallbackIcon: { type: Object, default: null },
});
const emit = defineEmits(['go', 'plus']);
</script>

<template>
  <div class="m-entries">
    <template v-for="(s, i) in sections" :key="`${i}-${s.title}`">
      <div v-if="s.title" class="m-band">{{ s.title }}</div>
      <div v-for="it in s.items" :key="it.key" class="m-entry" :data-entry="it.key">
        <button type="button" class="m-entry-main" :class="{ 'has-desc': !!it.desc }" @click="emit('go', it)">
          <el-icon v-if="it.icon || s.icon || fallbackIcon" class="m-entry-ico"><component :is="it.icon || s.icon || fallbackIcon" /></el-icon>
          <span class="m-entry-text">
            <span class="m-entry-title">{{ it.title }}</span>
            <span v-if="it.desc" class="m-entry-desc">{{ it.desc }}</span>
          </span>
          <el-icon v-if="!it.plus" class="m-entry-arrow"><ArrowRight /></el-icon>
        </button>
        <button
          v-if="it.plus"
          type="button"
          class="m-entry-plus"
          :disabled="it.plus.disabled"
          :title="it.plus.tip || `新增${it.title}`"
          :aria-label="`新增${it.title}`"
          @click="emit('plus', it)"
        >
          <el-icon><Plus /></el-icon>
        </button>
      </div>
    </template>
  </div>
</template>
