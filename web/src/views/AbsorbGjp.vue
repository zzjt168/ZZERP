<script setup>
// 吸收管家婆（AI 智管「快捷入口」）：独立入口，内容与「单据同步穿透」页底部的同步面板相同。
defineOptions({ name: 'AbsorbGjp' });
import AbsorbPanel from './smart/AbsorbPanel.vue';
</script>

<template>
  <div class="zz-page ag" data-absorb-page>
    <h2 class="zz-page-title">吸收管家婆</h2>
    <p class="zz-page-hint">把管家婆的单据、档案复制进泽众本地库。同步完成后可到「单据同步穿透」看各类单据的明细覆盖情况。</p>
    <AbsorbPanel />
  </div>
</template>

<style scoped>
.ag { max-width: 720px; }
</style>
