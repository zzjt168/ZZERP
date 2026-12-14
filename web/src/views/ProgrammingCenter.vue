<script setup>
// 编程中心：嵌入 OpenChamber Web UI（编码 Agent 的可视化工作台）。
// 纯新增页面，不改动任何现有 ERP 逻辑；iframe 独立沙箱，关闭标签即卸载，不影响其它页。
// 地址规则见 config/codeCenter.js：默认同域 /code/ 反代，可用本机覆盖或 VITE_CODE_CENTER_URL 改。
defineOptions({ name: 'SmartCode' });
import { computed, ref } from 'vue';
import { Refresh, EditPen, FullScreen } from '@element-plus/icons-vue';
import { getCodeCenterUrl, setCodeCenterUrl, CODE_CENTER_ALLOW_EDIT, CODE_CENTER_URL } from '@/config/codeCenter';

const src = ref(getCodeCenterUrl());
const frameKey = ref(0);
const editOpen = ref(false);
const draft = ref(src.value);
const isCustom = computed(() => src.value !== CODE_CENTER_URL);

function reload() {
  frameKey.value += 1;
}
function openExternal() {
  window.open(src.value, '_blank', 'noopener,noreferrer');
}
function saveAddress() {
  const v = (draft.value || '').trim();
  if (!v) return;
  setCodeCenterUrl(v);
  src.value = getCodeCenterUrl();
  editOpen.value = false;
  frameKey.value += 1;
}
function resetAddress() {
  setCodeCenterUrl('');
  src.value = getCodeCenterUrl();
  draft.value = src.value;
  editOpen.value = false;
  frameKey.value += 1;
}
</script>

<template>
  <section class="zz-code-center" aria-label="编程中心">
    <header class="zz-code-center__bar">
      <div class="zz-code-center__title">
        <span class="zz-code-center__dot" :class="{ 'is-custom': isCustom }" aria-hidden="true" />
        <span>编程中心</span>
        <span class="zz-code-center__hint">本地 AI 编码工作台</span>
      </div>
      <div class="zz-code-center__actions">
        <el-button text :icon="Refresh" @click="reload">刷新</el-button>
        <el-button text :icon="EditPen" v-if="CODE_CENTER_ALLOW_EDIT" @click="draft = src; editOpen = true">地址</el-button>
        <el-button text :icon="FullScreen" @click="openExternal">新窗口</el-button>
      </div>
    </header>

    <div class="zz-code-center__body">
      <iframe
        :key="frameKey"
        :src="src"
        title="编程中心（OpenChamber）"
        class="zz-code-center__frame"
        allow="clipboard-read; clipboard-write; fullscreen"
        referrerpolicy="same-origin"
      />
    </div>

    <el-dialog v-model="editOpen" title="编程中心地址" width="min(92vw, 480px)" align-center>
      <p class="zz-code-center__tip">
        默认同域 <code>/code/</code>（由服务器反代到本机 OpenChamber）。如需临时指向其它地址，可在此改写，仅保存在本机浏览器。
      </p>
      <el-input v-model="draft" placeholder="/code/ 或 https://…" @keyup.enter="saveAddress" />
      <template #footer>
        <el-button v-if="isCustom" @click="resetAddress">恢复默认</el-button>
        <el-button @click="editOpen = false">取消</el-button>
        <el-button type="primary" @click="saveAddress">保存并加载</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.zz-code-center {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--zz-page-bg);
}
.zz-code-center__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--zz-space-12);
  min-height: 40px;
  padding: 0 var(--zz-page-pad-x);
  background: var(--zz-head-bg);
  border-bottom: 1px solid var(--zz-border);
  flex: 0 0 auto;
}
.zz-code-center__title {
  display: flex;
  align-items: center;
  gap: var(--zz-space-8);
  font-size: var(--zz-fs-14);
  color: var(--zz-text);
}
.zz-code-center__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--zz-success-text);
}
.zz-code-center__dot.is-custom {
  background: var(--zz-warn-text);
}
.zz-code-center__hint {
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
}
.zz-code-center__actions {
  display: flex;
  align-items: center;
  gap: var(--zz-space-4);
}
.zz-code-center__actions :deep(.el-button) {
  min-height: var(--zz-tap-min);
}
.zz-code-center__body {
  flex: 1 1 auto;
  min-height: 0;
  padding: var(--zz-space-12) var(--zz-page-pad-x);
}
.zz-code-center__frame {
  display: block;
  width: 100%;
  height: 100%;
  border: 1px solid var(--zz-border);
  border-radius: 2px;
  background: #fff;
}
.zz-code-center__tip {
  margin: 0 0 var(--zz-space-12);
  font-size: var(--zz-fs-13);
  color: var(--zz-text-secondary);
  line-height: 1.6;
}
.zz-code-center__tip code {
  color: var(--zz-primary);
}
</style>
