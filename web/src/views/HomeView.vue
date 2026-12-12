<script setup>
import { useAppStore } from '@/stores/app';
import { fmtMoney } from '@/utils';

const app = useAppStore();
</script>

<template>
  <main style="padding: 24px; font-family: system-ui, sans-serif">
    <h1>泽众智管 · Vue 新版（Phase 1 脚手架）</h1>
    <p>示例金额格式化：{{ fmtMoney(1234567.891) }}</p>
    <button @click="app.checkHealth()">检查 /api/health</button>
    <pre v-if="app.health">{{ app.health }}</pre>
  </main>
</template>
