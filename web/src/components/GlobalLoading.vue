<script setup>
import { loadingVisible } from '@/api/loading';
</script>

<template>
  <Transition name="zz-gl">
    <div v-if="loadingVisible" class="zz-gl" role="progressbar" aria-label="加载中"><i /></div>
  </Transition>
</template>

<style scoped>
.zz-gl { position: fixed; top: 0; left: 0; right: 0; height: 2px; z-index: 4000; overflow: hidden; background: var(--el-color-primary-light-8); pointer-events: none; }
.zz-gl i { position: absolute; top: 0; bottom: 0; width: 30%; background: var(--zz-primary); animation: zz-gl-run 1s ease-in-out infinite; }
@keyframes zz-gl-run { 0% { left: -30%; } 100% { left: 100%; } }
.zz-gl-enter-active, .zz-gl-leave-active { transition: opacity var(--zz-tap-feedback-ms) ease; }
.zz-gl-enter-from, .zz-gl-leave-to { opacity: 0; }
</style>
