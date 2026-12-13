<script setup>
// 高危操作二次确认弹窗：先看清「会发生什么」（lines / 默认插槽放预览），再勾风险提示、输确认词（可再要求输一项，如账套库名），
// 全部满足「确认」才可点；Enter 不会提交，点遮罩不会关，窄屏全屏、按钮 ≥44px。
// 判定逻辑在 api/adapters/systemTools.js 的 dangerReady（纯函数，有单测）；真正调用接口由父组件在 @confirm 里做。
import { computed, reactive, ref, watch } from 'vue';
import { dangerReady } from '@/api/adapters/systemTools';
import { useIsWide } from '@/composables/useIsWide';

const props = defineProps({
  modelValue: Boolean,
  title: { type: String, default: '请确认' },
  /** 一句话讲清楚这次操作 */
  summary: { type: String, default: '' },
  /** 「会发生什么」要点 */
  lines: { type: Array, default: () => [] },
  /** 必须原样输入的确认词；空 = 只勾选不输入 */
  word: { type: String, default: '' },
  /** 再要求输入的一项：{ label, expected } */
  extra: { type: Object, default: null },
  /** 必须全部勾上的风险提示 [{ key, label }] */
  acks: { type: Array, default: () => [] },
  confirmText: { type: String, default: '确认执行' },
  busy: Boolean,
  danger: { type: Boolean, default: true },
});
const emit = defineEmits(['update:modelValue', 'confirm']);
const wide = useIsWide();

const visible = computed({ get: () => props.modelValue, set: (v) => emit('update:modelValue', v) });
const typed = ref('');
const extraTyped = ref('');
const checked = reactive({});

watch(
  () => props.modelValue,
  (v) => {
    if (!v) return;
    typed.value = '';
    extraTyped.value = '';
    for (const k of Object.keys(checked)) delete checked[k];
  },
);

const ready = computed(() =>
  dangerReady({
    word: props.word,
    typed: typed.value,
    extra: props.extra ? props.extra.expected : '',
    extraTyped: extraTyped.value,
    acks: props.acks,
    checked,
  }),
);

function onConfirm() {
  if (!ready.value || props.busy) return;
  emit('confirm', { typed: typed.value.trim(), extraTyped: extraTyped.value.trim(), checked: { ...checked } });
}
const close = () => !props.busy && (visible.value = false);
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="title"
    :width="wide ? '560px' : undefined"
    :fullscreen="!wide"
    append-to-body
    destroy-on-close
    class="zz-danger-dlg"
    :close-on-click-modal="false"
    :close-on-press-escape="!busy"
    :show-close="!busy"
    data-danger-dialog
  >
    <div class="dc">
      <p v-if="summary" class="dc-summary" data-danger-summary>{{ summary }}</p>
      <ul v-if="lines.length" class="dc-lines" data-danger-lines>
        <li v-for="(l, i) in lines" :key="i">{{ l }}</li>
      </ul>
      <slot />

      <div v-if="acks.length" class="dc-acks">
        <el-checkbox v-for="a in acks" :key="a.key" v-model="checked[a.key]" :data-danger-ack="a.key" class="dc-ack">{{ a.label }}</el-checkbox>
      </div>

      <div v-if="word" class="dc-field">
        <label class="dc-label">请输入确认词 <b class="dc-word" data-danger-word-text>{{ word }}</b></label>
        <el-input v-model="typed" :placeholder="word" autocomplete="off" data-danger-word @keydown.enter.prevent />
      </div>
      <div v-if="extra" class="dc-field">
        <label class="dc-label">{{ extra.label }} <b class="dc-word" data-danger-extra-text>{{ extra.expected }}</b></label>
        <el-input v-model="extraTyped" :placeholder="extra.expected" autocomplete="off" data-danger-extra @keydown.enter.prevent />
      </div>
    </div>
    <template #footer>
      <el-button class="dc-btn" :disabled="busy" data-danger-cancel @click="close">取消</el-button>
      <el-button class="dc-btn" :type="danger ? 'danger' : 'primary'" :disabled="!ready" :loading="busy" data-danger-submit @click="onConfirm">{{ confirmText }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.dc { display: flex; flex-direction: column; gap: var(--zz-space-12); font-size: var(--zz-fs-14); }
.dc-summary { margin: 0; font-weight: 600; color: var(--zz-danger); line-height: 1.6; }
.dc-lines { margin: 0; padding-left: 1.2em; color: var(--zz-text); line-height: 1.7; font-size: var(--zz-fs-13); }
.dc-acks { display: flex; flex-direction: column; gap: var(--zz-space-8); }
.dc-ack { height: auto; min-height: var(--zz-op-min); white-space: normal; align-items: flex-start; line-height: 1.5; }
.dc-ack :deep(.el-checkbox__label) { white-space: normal; font-size: var(--zz-fs-13); line-height: 1.5; }
.dc-ack :deep(.el-checkbox__input) { margin-top: 3px; }
.dc-field { display: flex; flex-direction: column; gap: var(--zz-space-4); }
.dc-label { font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.dc-word { color: var(--zz-danger); font-weight: 700; user-select: all; }
.dc-btn { min-height: var(--zz-op-min); }
</style>

<style>
/* 弹窗挂在 body 下，不能用 scoped；窄屏是全屏弹窗（便于软键盘下输入），底部按钮并排撑满、≥44px */
@media (max-width: 1023.98px) {
  .el-dialog.zz-danger-dlg .el-dialog__footer { display: flex; gap: var(--zz-op-gap, 8px); padding-bottom: calc(var(--zz-space-8) + env(safe-area-inset-bottom)); }
  .el-dialog.zz-danger-dlg .el-dialog__footer .el-button { flex: 1; min-width: 0; margin: 0; height: var(--zz-op-min); }
}
</style>
