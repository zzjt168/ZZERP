<script setup>
// 「添加到主屏幕」引导：工作台顶部的小横幅（banner，可「知道了」）与「我的」页的常驻说明（always）共用。
// 只在窄屏、还没从主屏幕图标打开时出现；Android 能弹系统安装框就给「添加到主屏幕」钮，iOS 给三步手动说明。
import { computed, onBeforeUnmount, ref } from 'vue';
import { useIsWide } from '@/composables/useIsWide';
import {
  canPrompt,
  detectPlatform,
  guideSteps,
  isStandalone,
  onPromptChange,
  promptInstall,
  readDismissed,
  shouldShowGuide,
  writeDismissed,
} from '@/utils/a2hs';

const props = defineProps({
  /** 常驻模式（「我的」页）：忽略「知道了」免打扰，但已安装 / 宽屏仍不显示 */
  always: { type: Boolean, default: false },
});

const wide = useIsWide();
const standalone = isStandalone();
const dismissedAt = ref(readDismissed());
const promptable = ref(canPrompt());
const off = onPromptChange((v) => (promptable.value = v));
onBeforeUnmount(off);

const platform = detectPlatform(typeof navigator === 'undefined' ? '' : navigator.userAgent, typeof navigator === 'undefined' ? 0 : navigator.maxTouchPoints);
const show = computed(() =>
  props.always ? !wide.value && !standalone : shouldShowGuide({ narrow: !wide.value, standalone, dismissedAt: dismissedAt.value }),
);
const steps = computed(() => guideSteps(platform, promptable.value));

function dismiss() {
  dismissedAt.value = Date.now();
  writeDismissed(dismissedAt.value);
}
async function install() {
  const r = await promptInstall();
  if (r === 'accepted') dismiss();
}
</script>

<template>
  <section v-if="show" class="a2hs" :class="{ 'is-always': always }" aria-label="添加到主屏幕">
    <div class="a2hs-head">
      <b class="a2hs-title">添加到主屏幕，像 App 一样打开</b>
      <span class="a2hs-sub">全屏、无地址栏，一键直达开单</span>
    </div>
    <ol class="a2hs-steps">
      <li v-for="(s, i) in steps" :key="i">{{ s }}</li>
    </ol>
    <div class="a2hs-ops">
      <el-button v-if="promptable" class="zz-op" type="primary" @click="install">添加到主屏幕</el-button>
      <el-button v-if="!always" class="zz-op" @click="dismiss">知道了</el-button>
    </div>
  </section>
</template>

<style scoped>
.a2hs { display: flex; flex-direction: column; gap: var(--zz-space-8); margin-bottom: var(--zz-space-12); padding: var(--zz-space-12); background: var(--zz-info-bg); border: 1px solid var(--el-color-primary-light-5); border-radius: 4px; }
.a2hs-head { display: flex; flex-direction: column; gap: var(--zz-space-4); }
.a2hs-title { font-size: var(--zz-fs-14); color: var(--zz-info-text); }
.a2hs-sub { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.a2hs-steps { margin: 0; padding-left: var(--zz-space-24); font-size: var(--zz-fs-13); color: var(--zz-text); line-height: 1.7; }
.a2hs-ops { display: flex; gap: var(--zz-op-gap); }
.a2hs-ops .el-button { flex: 1; margin: 0; }
.a2hs.is-always { background: #fff; border-color: var(--zz-border); }
.a2hs.is-always .a2hs-title { color: var(--zz-text); }
</style>
