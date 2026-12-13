<script setup>
// 输入条：文字 + 选图（可多张，发送前压缩）+ 发送；slot 放额外选项（如汇报的可见范围）。
import { computed, ref } from 'vue';
import { Picture, Close } from '@element-plus/icons-vue';
import { fileToPayload } from '@/utils/chatImage';
import { MAX_IMAGES, MAX_TEXT, validateOutgoing } from '@/utils/chatModel';
import { notifyError } from '@/utils/notify';
import { ElMessage } from 'element-plus';

const props = defineProps({
  placeholder: { type: String, default: '说点什么…' },
  sending: Boolean,
  disabled: Boolean,
  disabledText: { type: String, default: '' },
});
const emit = defineEmits(['send']);

const text = ref('');
const images = ref([]);
const fileEl = ref(null);
const busy = ref(false);

const canSend = computed(() => !props.sending && !busy.value && !props.disabled && (text.value.trim() || images.value.length));

async function onPick(e) {
  const files = Array.from(e.target.files || []);
  e.target.value = '';
  if (!files.length) return;
  if (images.value.length + files.length > MAX_IMAGES) {
    ElMessage.warning(`一次最多 ${MAX_IMAGES} 张图`);
    return;
  }
  busy.value = true;
  try {
    for (const f of files) images.value.push(await fileToPayload(f));
  } catch (err) {
    notifyError(err, '图片处理失败');
  } finally {
    busy.value = false;
  }
}

function submit() {
  const msg = validateOutgoing(text.value, images.value.length);
  if (msg) {
    ElMessage.warning(msg);
    return;
  }
  if (!canSend.value) return;
  emit('send', { text: text.value.trim(), images: images.value.map((i) => ({ data_b64: i.data_b64 })) });
}

function onKey(e) {
  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
    e.preventDefault();
    submit();
  }
}

/** 父组件发送成功后调用 */
function reset() {
  text.value = '';
  images.value = [];
}
defineExpose({ reset });
</script>

<template>
  <div class="cc" data-chat-composer>
    <div v-if="disabled" class="cc-off">{{ disabledText }}</div>
    <template v-else>
      <div v-if="$slots.default" class="cc-extra"><slot /></div>
      <div v-if="images.length" class="cc-thumbs">
        <span v-for="(im, i) in images" :key="i" class="cc-th">
          <img :src="im.preview" alt="待发送图片" />
          <button type="button" class="cc-x" aria-label="移除" @click="images.splice(i, 1)"><el-icon><Close /></el-icon></button>
        </span>
      </div>
      <div class="cc-bar">
        <button type="button" class="m-icon-btn cc-pic" aria-label="选图" data-chat-pick @click="fileEl && fileEl.click()"><el-icon><Picture /></el-icon></button>
        <input ref="fileEl" class="cc-file" type="file" accept="image/*" multiple data-chat-file @change="onPick" />
        <textarea
          v-model="text"
          class="cc-input"
          rows="1"
          :maxlength="MAX_TEXT"
          :placeholder="placeholder"
          data-chat-input
          @keydown="onKey"
        />
        <button type="button" class="cc-send" :disabled="!canSend" data-chat-send @click="submit">{{ sending ? '发送中' : '发送' }}</button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.cc { flex-shrink: 0; background: #f7f7f7; border-top: 1px solid var(--zz-border); padding-bottom: env(safe-area-inset-bottom); }
.cc-off { padding: var(--zz-space-16); text-align: center; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.cc-extra { display: flex; align-items: center; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-space-12) 0; font-size: var(--zz-fs-12); color: #666; }
.cc-thumbs { display: flex; gap: var(--zz-space-8); overflow-x: auto; padding: var(--zz-space-8) var(--zz-space-12) 0; }
.cc-th { position: relative; flex-shrink: 0; width: 56px; height: 56px; }
.cc-th img { width: 100%; height: 100%; object-fit: cover; border-radius: 4px; }
.cc-x { position: absolute; top: calc(-1 * var(--zz-space-8)); right: calc(-1 * var(--zz-space-8)); display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; font-size: 12px; color: #fff; background: rgba(0, 0, 0, 0.6); border: 0; border-radius: 50%; cursor: pointer; }
.cc-x::after { content: ''; position: absolute; inset: -12px; }
.cc-bar { display: flex; align-items: flex-end; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-space-12); }
.cc-pic { width: 40px; height: 40px; font-size: 24px; color: #555; }
.cc-file { display: none; }
.cc-input { flex: 1; min-width: 0; max-height: 120px; min-height: 40px; padding: var(--zz-space-8) var(--zz-space-12); font: inherit; font-size: var(--zz-fs-14); line-height: 1.4; color: var(--zz-text); background: #fff; border: 1px solid var(--zz-border); border-radius: 4px; outline: 0; resize: none; field-sizing: content; }
.cc-input:focus { border-color: var(--zz-m-accent); }
.cc-send { flex-shrink: 0; min-width: 64px; min-height: 40px; padding: 0 var(--zz-space-12); font: inherit; font-size: var(--zz-fs-14); color: #fff; background: var(--zz-m-accent); border: 0; border-radius: 4px; cursor: pointer; touch-action: manipulation; }
.cc-send:disabled { background: #c8e6e2; cursor: not-allowed; }
</style>
