<script setup>
// 编程中心：嵌入 OpenChamber Web UI（编码 Agent 的可视化工作台）。
// 纯新增页面，不改动任何现有 ERP 逻辑；iframe 独立沙箱，关闭标签即卸载，不影响其它页。
// 地址规则见 config/codeCenter.js：默认同域 /code/ 反代，可用本机覆盖或 VITE_CODE_CENTER_URL 改。
defineOptions({ name: 'SmartCode' });
import { computed, ref, onMounted, onBeforeUnmount } from 'vue';
import { Refresh, EditPen, FullScreen, Warning, Loading } from '@element-plus/icons-vue';
import { getCodeCenterUrl, setCodeCenterUrl, CODE_CENTER_ALLOW_EDIT, CODE_CENTER_URL } from '@/config/codeCenter';

const src = ref(getCodeCenterUrl());
const frameKey = ref(0);
const editOpen = ref(false);
const draft = ref(src.value);
const isCustom = computed(() => src.value !== CODE_CENTER_URL);

// iframe 加载状态
const iframeLoaded = ref(false);
const iframeError = ref(false);
const errorMessage = ref('');
const loading = ref(true);
const retryCount = ref(0);
const MAX_RETRY = 3;

// 加载完成
function handleLoad() {
  iframeLoaded.value = true;
  iframeError.value = false;
  loading.value = false;
  errorMessage.value = '';
}

// 加载失败
function handleError() {
  loading.value = false;
  iframeError.value = true;
  retryCount.value += 1;
  
  if (retryCount.value <= MAX_RETRY) {
    // 自动重试
    errorMessage.value = `连接失败（${retryCount.value}/${MAX_RETRY}），正在重试...`;
    setTimeout(() => {
      frameKey.value += 1;
      iframeLoaded.value = false;
      iframeError.value = false;
    }, 1000);
  } else {
    errorMessage.value = `无法连接 OpenChamber (${CODE_CENTER_URL})。请检查：1. 本机是否运行 OpenChamber；2. 地址是否正确。`;
  }
}

// 手动重试
function manualRetry() {
  retryCount.value = 0;
  frameKey.value += 1;
  iframeLoaded.value = false;
  iframeError.value = false;
  loading.value = true;
  errorMessage.value = '正在重新连接...';
}

// 刷新
function reload() {
  frameKey.value += 1;
  iframeLoaded.value = false;
  iframeError.value = false;
  loading.value = true;
  errorMessage.value = '';
}

// 在新窗口打开
function openExternal() {
  if (iframeError.value) {
    return;
  }
  window.open(src.value, '_blank', 'noopener,noreferrer');
}

// 保存地址
function saveAddress() {
  const v = (draft.value || '').trim();
  if (!v) return;
  setCodeCenterUrl(v);
  src.value = getCodeCenterUrl();
  editOpen.value = false;
  frameKey.value += 1;
  iframeLoaded.value = false;
  iframeError.value = false;
  loading.value = true;
  errorMessage.value = '';
}

// 重置地址
function resetAddress() {
  setCodeCenterUrl('');
  src.value = getCodeCenterUrl();
  draft.value = src.value;
  editOpen.value = false;
  frameKey.value += 1;
  iframeLoaded.value = false;
  iframeError.value = false;
  loading.value = true;
  errorMessage.value = '';
}

// 监听窗口大小变化
let resizeObserver = null;
onMounted(() => {
  // 尝试检测是否跨域
  try {
    const iframe = document.getElementById('code-center-iframe');
    if (iframe && iframe.contentWindow) {
      // 如果能访问 contentWindow，说明同源
      iframeLoaded.value = true;
      loading.value = false;
    }
  } catch (e) {
    // 跨域错误，等待 iframe 加载失败回调处理
  }
});

onBeforeUnmount(() => {
  if (resizeObserver) {
    resizeObserver.disconnect();
  }
});

// 检查是否跨域
function isCrossOrigin() {
  try {
    const iframe = document.getElementById('code-center-iframe');
    if (!iframe) return false;
    // 尝试访问 iframe 的 location
    const iframeWindow = iframe.contentWindow;
    if (iframeWindow && iframeWindow.location && iframeWindow.location.href) {
      return false; // 同源
    }
  } catch (e) {
    return true; // 跨域
  }
  return false;
}
</script>

<template>
  <section class="zz-code-center" aria-label="编程中心">
    <!-- 头部 -->
    <header class="zz-code-center__bar">
      <div class="zz-code-center__title">
        <span class="zz-code-center__dot" :class="{ 'is-custom': isCustom, 'is-error': iframeError }" aria-hidden="true" />
        <span>编程中心</span>
        <span class="zz-code-center__hint">本地 AI 编码工作台</span>
      </div>
      <div class="zz-code-center__actions">
        <el-button 
          v-if="iframeError" 
          text 
          type="danger"
          :icon="Warning" 
          @click="manualRetry"
        >
          重试
        </el-button>
        <el-button 
          v-else 
          text 
          :icon="Refresh" 
          @click="reload"
        >刷新</el-button>
        <el-button 
          v-if="CODE_CENTER_ALLOW_EDIT && !iframeError" 
          text 
          :icon="EditPen" 
          @click="draft = src; editOpen = true"
        >地址</el-button>
        <el-button 
          v-if="!iframeError" 
          text 
          :icon="FullScreen" 
          @click="openExternal"
        >新窗口</el-button>
      </div>
    </header>

    <!-- 错误/加载提示区域 -->
    <div v-if="loading || iframeError" class="zz-code-center__status-bar" :class="{ 'is-error': iframeError }">
      <Loading v-if="loading" class="zz-code-center__loader" />
      <Warning v-else-if="iframeError" class="zz-code-center__error-icon" />
      <span class="zz-code-center__status-text">{{ errorMessage || '正在连接 OpenChamber...' }}</span>
    </div>

    <!-- iframe 内容区域 -->
    <div class="zz-code-center__body">
      <div class="zz-code-center__iframe-wrapper" :class="{ 'has-error': iframeError }">
        <iframe
          :key="frameKey"
          :src="src"
          id="code-center-iframe"
          title="编程中心（OpenChamber）"
          class="zz-code-center__frame"
          allow="clipboard-read; clipboard-write; fullscreen; camera; microphone"
          referrerpolicy="same-origin"
          @load="handleLoad"
          @error="handleError"
          v-show="!iframeError"
        />
        <!-- 错误提示卡片 -->
        <div v-if="iframeError" class="zz-code-center__error-card">
          <div class="zz-code-center__error-icon-large">
            <Warning />
          </div>
          <h3 class="zz-code-center__error-title">连接失败</h3>
          <p class="zz-code-center__error-desc">{{ errorMessage }}</p>
          <div class="zz-code-center__error-actions">
            <el-button type="primary" @click="manualRetry">
              <Loading />
              重试
            </el-button>
            <el-button @click="resetAddress">
              恢复默认地址
            </el-button>
          </div>
          <div class="zz-code-center__error-tips">
            <p>💡 <strong>可能原因：</strong></p>
            <ul>
              <li>本机 OpenChamber 未启动（端口 :3000）</li>
              <li>地址配置错误（应为 <code>/code/</code> 或 <code>http://localhost:3000</code>）</li>
              <li>跨域限制（如使用独立域名，需设置 <code>OPENCHAMBER_FRAME_ANCESTORS</code>）</li>
            </ul>
            <p>💡 <strong>解决方案：</strong></p>
            <ul>
              <li>在终端运行 <code>npm run dev</code> 启动 OpenChamber</li>
              <li>检查地址是否正确，点击"地址"按钮修改</li>
              <li>查看 OpenChamber 文档配置 CORS</li>
            </ul>
          </div>
        </div>
      </div>
    </div>

    <!-- 地址编辑对话框 -->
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

/* 状态栏样式 */
.zz-code-center__status-bar {
  display: flex;
  align-items: center;
  gap: var(--zz-space-8);
  min-height: 40px;
  padding: 0 var(--zz-page-pad-x);
  background: var(--zz-bg-alpha);
  border-bottom: 1px solid var(--zz-border);
  font-size: var(--zz-fs-13);
}

.zz-code-center__status-bar.is-error {
  background: rgba(255, 77, 79, 0.1);
  border-color: rgba(255, 77, 79, 0.3);
}

.zz-code-center__loader {
  color: var(--zz-primary);
  animation: spin 1s linear infinite;
}

.zz-code-center__error-icon {
  color: var(--zz-warn-text);
}

.zz-code-center__status-text {
  color: var(--zz-text-secondary);
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

/* 错误卡片样式 */
.zz-code-center__iframe-wrapper {
  flex: 1 1 auto;
  min-height: 0;
  position: relative;
}

.zz-code-center__iframe-wrapper.has-error {
  display: flex;
  align-items: center;
  justify-content: center;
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

.zz-code-center__error-card {
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 8px;
  padding: var(--zz-space-24);
  max-width: 520px;
  width: 100%;
}

.zz-code-center__error-icon-large {
  width: 64px;
  height: 64px;
  background: rgba(255, 77, 79, 0.1);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto var(--zz-space-16);
}

.zz-code-center__error-icon-large :deep(.el-icon) {
  font-size: 32px;
  color: var(--zz-danger);
}

.zz-code-center__error-title {
  text-align: center;
  font-size: var(--zz-fs-16);
  color: var(--zz-text);
  margin-bottom: var(--zz-space-8);
}

.zz-code-center__error-desc {
  text-align: center;
  color: var(--zz-text-secondary);
  margin-bottom: var(--zz-space-16);
  font-size: var(--zz-fs-13);
  line-height: 1.6;
}

.zz-code-center__error-actions {
  display: flex;
  gap: var(--zz-space-12);
  justify-content: center;
  margin-bottom: var(--zz-space-24);
}

.zz-code-center__error-tips {
  background: var(--zz-bg-alpha);
  border-radius: 4px;
  padding: var(--zz-space-16);
  font-size: var(--zz-fs-13);
  line-height: 1.6;
}

.zz-code-center__error-tips p {
  margin: 0 0 var(--zz-space-8);
}

.zz-code-center__error-tips ul {
  margin: var(--zz-space-8) 0;
  padding-left: var(--zz-space-20);
}

.zz-code-center__error-tips code {
  background: var(--zz-bg-alpha);
  padding: 2px 6px;
  border-radius: 2px;
  font-family: monospace;
  font-size: var(--zz-fs-12);
  color: var(--zz-primary);
}

/* 底部样式 */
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

.zz-code-center__dot.is-error {
  background: var(--zz-danger);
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
