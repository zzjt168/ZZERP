<script setup>
// 摄像头扫码：getUserMedia 后置镜头 + 浏览器原生 BarcodeDetector（Chrome / Android WebView / 新 Safari 可用）。
// 不支持或没权限时给出原因，仍可改用扫码枪 / 手输；需要 https 或 localhost（浏览器限制）。
import { nextTick, onBeforeUnmount, ref, watch } from 'vue';
import { useIsWide } from '@/composables/useIsWide';
import { SCAN_FORMATS, SCAN_INTERVAL_MS, cameraSupport, pickCode } from './cameraScan';

const props = defineProps({ modelValue: { type: Boolean, default: false } });
const emit = defineEmits(['update:modelValue', 'scan']);

const wide = useIsWide();
const video = ref(null);
const state = ref('idle');
const message = ref('');
let stream = null;
let timer = 0;

function stop() {
  clearInterval(timer);
  timer = 0;
  if (stream) stream.getTracks().forEach((t) => t.stop());
  stream = null;
  if (video.value) video.value.srcObject = null;
}
const close = () => emit('update:modelValue', false);

async function start() {
  const sup = cameraSupport(window, navigator, location);
  if (!sup.ok) {
    state.value = 'error';
    message.value = sup.reason;
    return;
  }
  state.value = 'starting';
  message.value = '';
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false });
    await nextTick();
    if (!props.modelValue || !video.value) return stop();
    video.value.srcObject = stream;
    await video.value.play();
    const detector = new window.BarcodeDetector({ formats: SCAN_FORMATS });
    state.value = 'scanning';
    let busy = false;
    timer = setInterval(async () => {
      if (busy || !video.value || video.value.readyState < 2) return;
      busy = true;
      try {
        const code = pickCode(await detector.detect(video.value));
        if (code) {
          emit('scan', code);
          close();
        }
      } catch {
        // 单帧识别失败忽略，下一帧再试
      } finally {
        busy = false;
      }
    }, SCAN_INTERVAL_MS);
  } catch (e) {
    stop();
    state.value = 'error';
    message.value = e && e.name === 'NotAllowedError' ? '没有摄像头权限：请在浏览器地址栏允许使用摄像头后重试' : `打不开摄像头：${(e && e.message) || e}`;
  }
}

watch(
  () => props.modelValue,
  (open) => (open ? start() : stop()),
);
onBeforeUnmount(stop);
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    class="cam-dlg"
    :fullscreen="!wide"
    :width="wide ? '480px' : undefined"
    title="摄像头扫码"
    append-to-body
    @update:model-value="(v) => emit('update:modelValue', v)"
  >
    <div class="cam">
      <video ref="video" class="cam-video" playsinline muted />
      <p v-if="state === 'starting'" class="cam-tip">正在打开摄像头…</p>
      <p v-else-if="state === 'scanning'" class="cam-tip">把条码放进画面中间，识别后自动带入</p>
      <p v-else-if="state === 'error'" class="cam-err" role="alert">{{ message }}</p>
    </div>
    <template #footer>
      <el-button class="cam-btn" @click="close">关闭</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.cam { display: flex; flex-direction: column; gap: var(--tap-gap); }
.cam-video { width: 100%; max-height: 60vh; background: #000; border-radius: 4px; object-fit: cover; }
.cam-tip { margin: 0; text-align: center; font-size: var(--zz-fs-14); color: var(--zz-text-secondary); }
.cam-err { margin: 0; text-align: center; font-size: var(--zz-fs-14); color: var(--zz-danger); }
.cam-btn { width: 100%; height: var(--tap-min); }
</style>
