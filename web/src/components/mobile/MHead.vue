<script setup>
// 窄屏页头（管家婆同款）：左 / 中 / 右三段，中间标题或分段控件；back 时左侧给返回钮。
import { ArrowLeft } from '@element-plus/icons-vue';
import { useRouter } from 'vue-router';

defineProps({ title: { type: String, default: '' }, back: Boolean });
const router = useRouter();
const goBack = () => (window.history.length > 1 ? router.back() : router.push('/'));
</script>

<template>
  <header class="m-head">
    <div class="m-head-side">
      <button v-if="back" type="button" class="m-icon-btn" aria-label="返回" @click="goBack"><el-icon><ArrowLeft /></el-icon></button>
      <slot name="left" />
    </div>
    <slot>
      <h1 class="m-head-title">{{ title }}</h1>
    </slot>
    <div class="m-head-side is-end"><slot name="right" /></div>
  </header>
</template>

<style scoped>
.m-head :deep(h1) { margin: 0; }
</style>
