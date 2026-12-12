<script>
export default { name: 'Home' };
</script>

<script setup>
import { useAppStore } from '@/stores/app';
import { fmtMoney } from '@/utils';

const app = useAppStore();
</script>

<template>
  <div class="zz-page">
    <h2 class="zz-page-title">首页</h2>
    <p class="zz-page-hint">Vue 新版壳层（Phase 2）。示例金额格式化：{{ fmtMoney(1234567.891) }}</p>
    <el-button type="primary" @click="app.checkHealth()">检查 /api/health</el-button>
    <pre v-if="app.health" style="font-size: var(--zz-fs-12)">{{ app.health }}</pre>
  </div>
</template>
