<script>
export default { name: 'Settings' };
</script>

<script setup>
import A2hsGuide from '@/components/A2hsGuide.vue';
import { useIsWide } from '@/composables/useIsWide';
import { useAuthStore } from '@/stores/auth';
import { isStandalone } from '@/utils/a2hs';
import { useSettingsStore } from '@/stores/settings';
import { FONT_LEVELS } from '@/utils/fontScale';

const settings = useSettingsStore();
const auth = useAuthStore();
const wide = useIsWide();
const standalone = isStandalone();
</script>

<template>
  <div class="zz-page st">
    <h2 class="zz-page-title">我的 · 基础设置</h2>
    <p class="zz-page-hint">当前账号：{{ auth.user }}<template v-if="auth.dept">（{{ auth.dept }}）</template></p>

    <section v-if="!wide && !standalone" class="st-sec">
      <h3 class="st-h">添加到主屏幕</h3>
      <A2hsGuide always />
    </section>

    <section class="st-sec">
      <h3 class="st-h">字体大小</h3>
      <p class="zz-page-hint">表格、卡片、表单、按钮、弹窗一起跟随；只保存在本机浏览器。顶栏的「Aa」也可以快速切换。</p>
      <div class="st-levels" role="radiogroup" aria-label="字体大小">
        <button
          v-for="l in FONT_LEVELS"
          :key="l.value"
          type="button"
          class="st-level"
          :class="{ 'is-on': settings.fontLevel === l.value }"
          role="radio"
          :aria-checked="settings.fontLevel === l.value"
          :data-font-option="l.value"
          @click="settings.setFontLevel(l.value)"
        >
          <b>{{ l.label }}</b>
          <span>示例文字 1,234.50</span>
        </button>
      </div>
    </section>

    <section class="st-sec">
      <h3 class="st-h">更多设置</h3>
      <p class="st-soon">即将上线</p>
      <p class="zz-page-hint">账号、打印、权限等设置正在迁移到新版，暂请使用旧版页面。</p>
    </section>
  </div>
</template>

<style scoped>
.st-sec { margin-bottom: var(--zz-space-24); }
.st-h { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.st-levels { display: flex; flex-wrap: wrap; gap: var(--zz-space-12); }
.st-level {
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-4);
  min-width: 140px;
  min-height: var(--zz-tap-min);
  padding: var(--zz-space-12) var(--zz-space-16);
  font: inherit;
  text-align: left;
  color: var(--zz-text);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 4px;
  cursor: pointer;
  touch-action: manipulation;
  transition: background var(--zz-tap-feedback-ms) ease;
}
.st-level:active { background: var(--zz-tap-active-bg); }
.st-level.is-on { border-color: var(--zz-primary); background: var(--zz-info-bg); color: var(--zz-primary); }
.st-level span { font-size: var(--zz-fs-14); color: var(--zz-text-secondary); }
.st-soon { display: inline-block; margin: 0 0 var(--zz-space-8); padding: 0 var(--zz-space-8); line-height: 22px; background: var(--zz-info-bg); color: var(--zz-info-text); border-radius: 2px; font-size: var(--zz-fs-12); }
</style>
