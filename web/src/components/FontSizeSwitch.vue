<script setup>
// 顶栏「Aa」字号快捷切换：标准 / 大 / 特大；选择即时生效并存本机。
import { computed } from 'vue';
import { useSettingsStore } from '@/stores/settings';
import { FONT_LEVELS, levelInfo } from '@/utils/fontScale';

const settings = useSettingsStore();
const current = computed(() => levelInfo(settings.fontLevel));
</script>

<template>
  <el-dropdown trigger="click" placement="bottom-end" @command="settings.setFontLevel">
    <button type="button" class="zz-fs-btn" :title="`字体大小：${current.label}`" aria-label="字体大小" data-testid="font-switch">
      <span class="aa"><small>A</small>A</span>
    </button>
    <template #dropdown>
      <el-dropdown-menu>
        <el-dropdown-item
          v-for="l in FONT_LEVELS"
          :key="l.value"
          :command="l.value"
          :class="{ 'is-current': l.value === settings.fontLevel }"
          :data-font-option="l.value"
        >
          {{ l.label }}{{ l.value === settings.fontLevel ? '  ✓' : '' }}
        </el-dropdown-item>
      </el-dropdown-menu>
    </template>
  </el-dropdown>
</template>

<style scoped>
.zz-fs-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 32px;
  height: var(--el-component-size, 32px);
  padding: 0 var(--zz-space-8);
  color: var(--zz-text);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 2px;
  cursor: pointer;
  touch-action: manipulation;
}
.zz-fs-btn:active { background: var(--zz-tap-active-bg); }
.aa { font-weight: 600; font-size: var(--zz-fs-16); line-height: 1; }
.aa small { font-size: var(--zz-fs-12); }
:global(.el-dropdown-menu__item.is-current) { color: var(--zz-primary); font-weight: 600; }
@media (max-width: 1023.98px) {
  .zz-fs-btn { position: relative; min-width: var(--zz-tap-min); height: var(--zz-btn-h); }
  .zz-fs-btn::after { content: ''; position: absolute; inset: calc(-1 * max(0px, (var(--tap-min) - 100%) / 2)); }
  :global(.el-dropdown-menu__item) { min-height: var(--zz-tap-min); }
}
</style>
