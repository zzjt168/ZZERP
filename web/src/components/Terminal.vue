<script setup>
// 终端组件：在编程中心内嵌终端，支持命令执行
// 功能：命令历史、自动补全、执行结果高亮、清空
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from 'vue';

const props = defineProps({
  placeholder: {
    type: String,
    default: '输入命令，按 Enter 执行'
  },
  prompt: {
    type: String,
    default: '$ '
  }
});

const emits = defineEmits(['command']);

const inputRef = ref(null);
const outputRef = ref(null);
const command = ref('');
const history = ref([]);
const historyIndex = ref(-1);
const isProcessing = ref(false);

// 执行命令
async function executeCommand() {
  const cmd = command.value.trim();
  if (!cmd) return;

  // 保存到历史
  history.value.push({ type: 'input', content: cmd });
  historyIndex.value = history.value.length;

  // 清空输入
  command.value = '';
  emits('command', cmd);
}

// 键盘事件
function handleKeydown(e) {
  if (e.key === 'Enter') {
    e.preventDefault();
    executeCommand();
  } else if (e.key === 'ArrowUp') {
    e.preventDefault();
    if (historyIndex.value > 0) {
      historyIndex.value--;
      command.value = history.value[historyIndex.value].content;
    }
  } else if (e.key === 'ArrowDown') {
    e.preventDefault();
    if (historyIndex.value < history.value.length - 1) {
      historyIndex.value++;
      command.value = history.value[historyIndex.value].content;
    } else {
      historyIndex.value = history.value.length;
      command.value = '';
    }
  }
}

// 添加输出
function addOutput(type, content) {
  history.value.push({ type, content });
  nextTick(() => {
    scrollToBottom();
  });
}

// 滚动到底部
function scrollToBottom() {
  if (outputRef.value) {
    outputRef.value.scrollTop = outputRef.value.scrollHeight;
  }
}

// 清空输出
function clearOutput() {
  history.value = [];
}

// 焦点
function focusInput() {
  if (inputRef.value) {
    inputRef.value.focus();
  }
}

onMounted(() => {
  focusInput();
});

onBeforeUnmount(() => {
  // 清理
});

// 计算输出内容
const displayOutput = computed(() => {
  return history.value.map((item) => {
    if (item.type === 'input') {
      return `<div class="zz-terminal__line zz-terminal__input"><span class="zz-terminal__prompt">${props.prompt}</span>${escapeHtml(item.content)}</div>`;
    } else if (item.type === 'output') {
      return `<div class="zz-terminal__line zz-terminal__output">${formatOutput(item.content)}</div>`;
    } else if (item.type === 'error') {
      return `<div class="zz-terminal__line zz-terminal__error">${escapeHtml(item.content)}</div>`;
    } else if (item.type === 'info') {
      return `<div class="zz-terminal__line zz-terminal__info">${escapeHtml(item.content)}</div>`;
    }
    return '';
  }).join('');
});

// HTML 转义
function escapeHtml(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

// 格式化输出（简单高亮）
function formatOutput(output) {
  let formatted = escapeHtml(output);
  
  // 高亮成功信息
  formatted = formatted.replace(/\[SUCCESS\]/g, '<span class="zz-terminal__success">[SUCCESS]</span>');
  formatted = formatted.replace(/(success|done|ok|finished)/gi, '<span class="zz-terminal__success">$1</span>');
  
  // 高亮错误信息
  formatted = formatted.replace(/\[ERROR\]/g, '<span class="zz-terminal__error">[ERROR]</span>');
  formatted = formatted.replace(/(error|failed|failed|fatal)/gi, '<span class="zz-terminal__error">$1</span>');
  
  // 高亮警告信息
  formatted = formatted.replace(/\[WARNING\]/g, '<span class="zz-terminal__warning">[WARNING]</span>');
  formatted = formatted.replace(/(warning|warn)/gi, '<span class="zz-terminal__warning">$1</span>');
  
  return formatted;
}

// 用于模板中的 props 访问（defineProps 已声明，此处不再重复定义）

// 暴露给父组件：外部可以把执行结果写回终端
defineExpose({ addOutput, clearOutput, focusInput });
</script>

<template>
  <div class="zz-terminal">
    <!-- 终端头部 -->
    <div class="zz-terminal__header">
      <span class="zz-terminal__title">终端</span>
      <div class="zz-terminal__actions">
        <el-button text size="small" @click="clearOutput">
          <span>清空</span>
        </el-button>
      </div>
    </div>

    <!-- 输出区域 -->
    <div class="zz-terminal__output" ref="outputRef" v-html="displayOutput" />

    <!-- 输入区域 -->
    <div class="zz-terminal__input-line">
      <span class="zz-terminal__prompt">{{ prompt }}</span>
      <input
        ref="inputRef"
        v-model="command"
        @keydown="handleKeydown"
        :placeholder="placeholder"
        class="zz-terminal__input"
        autocomplete="off"
        spellcheck="false"
        :disabled="isProcessing"
      />
    </div>
  </div>
</template>

<style scoped>
.zz-terminal {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: #1e1e1e;
  color: #d4d4d4;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.5;
}

/* 终端头部 */
.zz-terminal__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--zz-space-8) var(--zz-page-pad-x);
  background: #3c3c3c;
  border-bottom: 1px solid #252526;
}

.zz-terminal__title {
  font-weight: 500;
  color: #d4d4d4;
  font-size: var(--zz-fs-13);
}

.zz-terminal__actions :deep(.el-button) {
  min-height: var(--zz-tap-min);
  padding: 0 var(--zz-space-8);
  font-size: var(--zz-fs-12);
}

/* 输出区域 */
.zz-terminal__output {
  flex: 1 1 auto;
  min-height: 0;
  padding: var(--zz-space-8) var(--zz-page-pad-x);
  overflow-y: auto;
  scroll-behavior: smooth;
}

.zz-terminal__line {
  white-space: pre-wrap;
  word-wrap: break-word;
  word-break: break-all;
  margin: var(--zz-space-4) 0;
  padding: var(--zz-space-2) var(--zz-space-4);
  border-radius: 2px;
}

.zz-terminal__input {
  color: #d4d4d4;
}

.zz-terminal__input .zz-terminal__prompt {
  color: #4fc1ff;
  font-weight: 500;
}

.zz-terminal__output {
  color: #cccccc;
}

.zz-terminal__error {
  color: #f48771;
  background: rgba(244, 135, 113, 0.1);
}

.zz-terminal__success {
  color: #91d306;
}

.zz-terminal__warning {
  color: #fcba04;
}

.zz-terminal__info {
  color: #58a6ff;
}

/* 输入行 */
.zz-terminal__input-line {
  display: flex;
  padding: var(--zz-space-8) var(--zz-page-pad-x);
  background: #1e1e1e;
  border-top: 1px solid #252526;
}

.zz-terminal__input-line .zz-terminal__prompt {
  color: #4fc1ff;
  font-weight: 500;
  white-space: nowrap;
}

.zz-terminal__input {
  flex: 1 1 auto;
  margin-left: var(--zz-space-8);
  background: transparent;
  border: none;
  color: #d4d4d4;
  font-family: inherit;
  font-size: inherit;
  line-height: inherit;
  outline: none;
  resize: none;
}

.zz-terminal__input::placeholder {
  color: #5c5c5c;
}

.zz-terminal__input:disabled {
  background: rgba(0, 0, 0, 0.2);
}
</style>
