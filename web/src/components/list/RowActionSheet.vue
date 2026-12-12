<script setup>
// 手机窄屏表格的行操作面板：操作列右 sticky 只放一个「操作」钮，点开这里。
// 面板里原样渲染页面的 col-ops 插槽（编辑 / 审核 / 删除…），每个钮通栏、≥44 高、间距 8；点任一可用的钮后自动收起。
import { nextTick } from 'vue';

defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '' },
});
const emit = defineEmits(['update:modelValue']);

const close = () => emit('update:modelValue', false);

function onBodyClick(e) {
  const btn = e.target.closest('.el-button');
  if (btn && !btn.classList.contains('is-disabled') && !btn.disabled) nextTick(close);
}
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    class="ras-drawer"
    direction="btt"
    size="auto"
    :title="title || '操作'"
    append-to-body
    @update:model-value="(v) => emit('update:modelValue', v)"
  >
    <div class="ras-body" @click="onBodyClick">
      <slot />
      <el-button class="ras-cancel" @click="close">取消</el-button>
    </div>
  </el-drawer>
</template>

<style>
.ras-drawer.el-drawer { height: auto !important; max-height: 70vh; padding-bottom: env(safe-area-inset-bottom); }
.ras-drawer .ras-body { display: flex; flex-direction: column; gap: var(--zz-op-gap); }
.ras-drawer .ras-body > .el-button,
.ras-drawer .ras-body > span { width: 100%; display: flex; margin: 0; }
.ras-drawer .ras-body .el-button.zz-op { width: 100%; justify-content: center; margin: 0; }
.ras-drawer .ras-cancel.el-button { width: 100%; height: var(--zz-op-min); margin: 0; }
</style>
