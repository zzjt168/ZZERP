<script setup>
// 窄屏分页：一个通栏大按钮「加载更多」代替页码；全部载完后变成一行提示。视觉 28、热区 --tap-min。
defineProps({
  shown: { type: Number, default: 0 },
  total: { type: Number, default: 0 },
  loading: Boolean,
});
const emit = defineEmits(['more']);
</script>

<template>
  <div class="zz-loadmore">
    <el-button v-if="shown < total" class="zz-loadmore-btn" :loading="loading" @click="emit('more')">加载更多（{{ shown }} / {{ total }}）</el-button>
    <span v-else class="zz-loadmore-end">{{ total ? `已显示全部 ${total} 条` : '' }}</span>
  </div>
</template>

<style scoped>
.zz-loadmore { width: 100%; }
.zz-loadmore-btn.el-button { width: 100%; font-size: var(--zz-fs-14); }
.zz-loadmore-end { display: block; text-align: center; line-height: var(--zz-op-min); font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
@media (max-width: 1023.98px) and (max-height: 520px) {
  .zz-loadmore { width: auto; }
  .zz-loadmore-btn.el-button { width: auto; }
}
</style>
