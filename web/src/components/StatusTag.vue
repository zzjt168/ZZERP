<script setup>
// DESIGN.md「状态：用 statusTag」的 Vue 版：语义色只取 tokens.css（success / warn / info / muted）
defineProps({
  label: { type: String, default: '' },
  tone: { type: String, default: 'muted' },
});
</script>

<template>
  <span class="zz-status" :class="`is-${tone}`">{{ label || '—' }}</span>
</template>

<style scoped>
.zz-status {
  display: inline-block;
  min-width: 52px;
  padding: 0 var(--zz-space-8);
  height: 22px;
  line-height: 22px;
  border-radius: 2px;
  text-align: center;
  font-size: var(--zz-fs-12);
  white-space: nowrap;
}
.is-success { background: var(--zz-success-bg); color: var(--zz-success-text); }
.is-warn { background: var(--zz-warn-bg); color: var(--zz-warn-text); }
.is-info { background: var(--zz-info-bg); color: var(--zz-info-text); }
.is-muted { background: var(--zz-muted-bg); color: var(--zz-muted-text); }
</style>
