<script setup>
// 列表筛选标签组（日期 / 状态 / 多选弹窗型）。宽屏贴在筛选条下方；窄屏放进「筛选」抽屉里（wrap 换行，不再横向铺满整屏）。
import { pickSummary } from './pickSheet';

defineProps({
  groups: { type: Array, default: () => [] },
  filters: { type: Object, default: () => ({}) },
  pickers: { type: Array, default: () => [] },
  picked: { type: Object, default: () => ({}) },
  wrap: Boolean,
});
const emit = defineEmits(['pick', 'open-picker']);
</script>

<template>
  <div class="lfb-chips" :class="{ 'is-wrap': wrap }">
    <div v-for="g in groups" :key="g.key" class="lfb-group">
      <span class="lfb-label">{{ g.label }}</span>
      <button type="button" class="lfb-chip" :class="{ 'is-on': !filters[g.key] }" @click="emit('pick', g, '')">全部</button>
      <button
        v-for="o in g.options"
        :key="o.value"
        type="button"
        class="lfb-chip"
        :class="{ 'is-on': filters[g.key] === o.value }"
        @click="emit('pick', g, o.value)"
      >
        {{ o.label }}
      </button>
    </div>
    <div v-for="p in pickers" :key="p.key" class="lfb-group">
      <span class="lfb-label">{{ p.label }}</span>
      <button type="button" class="lfb-chip lfb-pick" :class="{ 'is-on': (picked[p.key] || []).length }" :data-picker="p.key" @click="emit('open-picker', p)">
        {{ pickSummary(p.options, picked[p.key] || []) }}<span class="lfb-pick-caret" aria-hidden="true">▾</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.lfb-chips { display: flex; flex-direction: column; gap: var(--zz-space-4); padding: 0 var(--zz-page-pad-x) var(--zz-space-8); }
.lfb-group { display: flex; align-items: center; gap: var(--zz-space-8); min-width: 0; overflow-x: auto; -webkit-overflow-scrolling: touch; scrollbar-width: none; }
.lfb-group::-webkit-scrollbar { display: none; }
.lfb-label { flex-shrink: 0; min-width: 32px; font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.lfb-chip {
  flex-shrink: 0;
  height: calc(var(--el-component-size, 32px));
  padding: 0 var(--zz-space-12);
  font: inherit;
  font-size: var(--zz-fs-13);
  color: var(--zz-text);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 2px;
  cursor: pointer;
  white-space: nowrap;
  touch-action: manipulation;
  transition: background var(--zz-tap-feedback-ms) ease;
}
.lfb-pick-caret { margin-left: var(--zz-space-4); font-size: var(--zz-fs-12); }
.lfb-chip:active { background: var(--zz-tap-active-bg); }
.lfb-chip.is-on { color: var(--zz-primary); border-color: var(--zz-primary); background: var(--zz-info-bg); font-weight: 600; }

/* 抽屉里：标签换行、不横滑；字号 14 / 次要 12 不放大 */
.is-wrap.lfb-chips { gap: var(--zz-space-12); padding: 0; }
.is-wrap .lfb-group { flex-wrap: wrap; overflow: visible; row-gap: var(--zz-space-8); align-items: center; }
.is-wrap .lfb-label { flex: 0 0 100%; min-width: 0; font-size: var(--zz-fs-12); }

@media (max-width: 1023.98px) {
  .lfb-chips { gap: var(--tap-gap); padding: 0 var(--zz-space-8) var(--zz-space-8); }
  /* 标签：视觉 28、热区 40（::after 外扩） */
  .lfb-group { padding-block: calc((var(--tap-min) - var(--zz-btn-h)) / 2); }
  .lfb-chip { position: relative; height: var(--zz-btn-h); padding: 0 var(--zz-space-16); font-size: var(--zz-fs-14); }
  .lfb-chip::after { content: ''; position: absolute; inset: calc(-1 * max(0px, (var(--tap-min) - 100%) / 2)); }
  .is-wrap.lfb-chips { gap: var(--zz-space-4); padding: 0; }
  .is-wrap .lfb-group { padding-block: 0; row-gap: var(--zz-space-12); }
}
</style>
