<script setup>
// 编程中心：ZZCoder 工作台（原生页，不依赖 OpenChamber）+ 可选的 OpenChamber iframe 页签。
// 纯新增页面，不改动现有 ERP 逻辑；后端地址可页面内临时改写，只存本机 localStorage。
defineOptions({ name: 'SmartCode' });
import { computed, onMounted, ref } from 'vue';
import { Refresh, EditPen, FullScreen, Warning, Loading } from '@element-plus/icons-vue';
import Terminal from '@/components/Terminal.vue';
import {
  CODE_CENTER_ALLOW_EDIT,
  CODE_CENTER_API,
  getCoderApi,
  getCodeCenterUrl,
  setCoderApi,
  setCodeCenterUrl,
} from '@/config/codeCenter';
import {
  listSessions,
  connectSession,
  disconnectSession,
  listNodes,
  registerNode,
  listTasks,
  createTask,
  pauseTask,
  resumeTask,
  cancelTask,
} from '@/api/zzcoder';
import { useZzcoderWs } from '@/composables/useZzcoderWs';

const TABS = [
  { key: 'session', label: '会话' },
  { key: 'node', label: '节点' },
  { key: 'task', label: '任务' },
  { key: 'terminal', label: '终端' },
  { key: 'chamber', label: 'OpenChamber' },
];

const tab = ref('session');

/* ---------- 后端连接状态 ---------- */
const apiBase = ref(getCoderApi());
const backend = ref('unknown'); // unknown | online | offline
const backendMsg = ref('正在探测后端…');

const ws = useZzcoderWs({ onMessage: () => { backend.value = 'online'; } });

const backendText = computed(() => ({
  online: '后端在线',
  offline: '后端离线',
  unknown: '探测中',
}[backend.value]));

/* ---------- 数据 ---------- */
const sessions = ref([]);
const nodes = ref([]);
const tasks = ref([]);
const loading = ref(false);
const errorText = ref('');

function fmtTime(ts) {
  if (!ts) return '—';
  const d = new Date(Number(ts));
  if (Number.isNaN(d.getTime())) return '—';
  const p = (n) => String(n).padStart(2, '0');
  return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

async function refreshAll() {
  loading.value = true;
  errorText.value = '';
  const [s, n, t] = await Promise.allSettled([listSessions(), listNodes(), listTasks(50)]);
  if (s.status === 'fulfilled') sessions.value = Array.isArray(s.value) ? s.value : [];
  if (n.status === 'fulfilled') nodes.value = Array.isArray(n.value) ? n.value : [];
  if (t.status === 'fulfilled') tasks.value = Array.isArray(t.value) ? t.value : [];
  const failed = [s, n, t].find((r) => r.status === 'rejected');
  if (failed) {
    backend.value = 'offline';
    errorText.value = failed.reason && failed.reason.message ? failed.reason.message : '后端请求失败';
  } else {
    backend.value = 'online';
    backendMsg.value = `已连接 ${apiBase.value}`;
  }
  loading.value = false;
}

async function reload() {
  await refreshAll();
}

/* ---------- 会话 ---------- */
const connectForm = ref({ nodeId: '', deviceName: '手机 · 编程中心' });
const connecting = ref(false);

async function doConnect() {
  const nodeId = connectForm.value.nodeId || (nodes.value[0] && nodes.value[0].nodeId);
  if (!nodeId) return;
  connecting.value = true;
  try {
    const s = await connectSession(nodeId, `dev-${Date.now()}`, connectForm.value.deviceName);
    if (s) sessions.value = [s, ...sessions.value];
    await refreshAll();
  } catch (e) {
    errorText.value = e.message;
  } finally {
    connecting.value = false;
  }
}

async function doDisconnect(id) {
  try {
    await disconnectSession(id);
    sessions.value = sessions.value.filter((s) => s.id !== id);
  } catch (e) {
    errorText.value = e.message;
  }
}

/* ---------- 节点 ---------- */
const nodeForm = ref({ nodeName: 'Mac', platform: 'macOS', location: '本地' });
const registering = ref(false);

async function doRegisterNode() {
  const name = (nodeForm.value.nodeName || '').trim();
  if (!name) return;
  registering.value = true;
  try {
    const nodeId = `${name.toLowerCase().replace(/\s+/g, '-')}-${Date.now().toString(36)}`;
    await registerNode({ nodeId, nodeName: name, platform: nodeForm.value.platform, location: nodeForm.value.location });
    await refreshAll();
  } catch (e) {
    errorText.value = e.message;
  } finally {
    registering.value = false;
  }
}

/* ---------- 任务 ---------- */
const taskForm = ref({ title: '', command: '', workdir: '', priority: 1 });
const creating = ref(false);

async function doCreateTask(payload) {
  const body = payload || {
    title: taskForm.value.title,
    command: taskForm.value.command,
    workdir: taskForm.value.workdir,
    priority: Number(taskForm.value.priority) || 1,
  };
  if (!body.title) return null;
  creating.value = true;
  try {
    const task = await createTask(body);
    if (task) tasks.value = [task, ...tasks.value];
    return task;
  } catch (e) {
    errorText.value = e.message;
    return null;
  } finally {
    creating.value = false;
  }
}

async function doTaskAction(kind, taskId) {
  const fn = { pause: pauseTask, resume: resumeTask, cancel: cancelTask }[kind];
  if (!fn) return;
  try {
    await fn(taskId);
    await refreshAll();
  } catch (e) {
    errorText.value = e.message;
  }
}

/* ---------- 终端（命令以任务形式提交，不直接执行 shell） ---------- */
const terminalRef = ref(null);

async function onTerminalCommand(cmd) {
  const task = await doCreateTask({ title: cmd, command: cmd, workdir: taskForm.value.workdir, priority: 1 });
  if (task) {
    terminalRef.value?.addOutput('info', `已提交为任务 ${task.taskId}（状态 ${task.status}）`);
    tab.value = 'task';
  } else {
    terminalRef.value?.addOutput('error', '提交失败：后端不可用或标题为空');
  }
}

/* ---------- 地址设置 ---------- */
const editOpen = ref(false);
const draftApi = ref(apiBase.value);
const draftUrl = ref(getCodeCenterUrl());
const isCustom = computed(() => apiBase.value !== CODE_CENTER_API);

function openAddress() {
  draftApi.value = apiBase.value;
  draftUrl.value = getCodeCenterUrl();
  editOpen.value = true;
}

function saveAddress() {
  setCoderApi(draftApi.value);
  setCodeCenterUrl(draftUrl.value);
  apiBase.value = getCoderApi();
  iframeSrc.value = getCodeCenterUrl();
  editOpen.value = false;
  frameKey.value += 1;
  reload();
  ws.reconnect();
}

function resetAddress() {
  setCoderApi('');
  setCodeCenterUrl('');
  draftApi.value = getCoderApi();
  draftUrl.value = getCodeCenterUrl();
  apiBase.value = getCoderApi();
  iframeSrc.value = getCodeCenterUrl();
  editOpen.value = false;
  frameKey.value += 1;
  reload();
  ws.reconnect();
}

/* ---------- OpenChamber iframe ---------- */
const iframeSrc = ref(getCodeCenterUrl());
const frameKey = ref(0);
const iframeLoaded = ref(false);
const iframeError = ref(false);
const iframeLoading = ref(false);
const iframeMsg = ref('');
let retryCount = 0;

function loadFrame() {
  iframeLoading.value = true;
  iframeError.value = false;
  iframeMsg.value = '';
  frameKey.value += 1;
}

function onFrameLoad() {
  iframeLoading.value = false;
  iframeLoaded.value = true;
}

function onFrameError() {
  iframeLoading.value = false;
  iframeError.value = true;
  retryCount += 1;
  if (retryCount <= 3) {
    iframeMsg.value = `连接失败（${retryCount}/3），正在重试…`;
    setTimeout(loadFrame, 1000);
  } else {
    iframeMsg.value = `连不上 ${iframeSrc.value}：本机 OpenChamber 没启动，或服务器没配 /code/ 反代。`;
  }
}

function openExternal() {
  window.open(iframeSrc.value, '_blank', 'noopener,noreferrer');
}

onMounted(async () => {
  await reload();
  ws.connect();
});
</script>

<template>
  <section class="zz-code" aria-label="编程中心">
    <!-- 顶部：状态 + 操作 -->
    <header class="zz-code__bar">
      <div class="zz-code__title">
        <span class="zz-code__dot" :class="`is-${backend}`" aria-hidden="true" />
        <span>编程中心</span>
        <span class="zz-code__hint">{{ backendText }} · {{ apiBase }}</span>
      </div>
      <div class="zz-code__actions">
        <el-button text :icon="Refresh" :loading="loading" @click="reload">刷新</el-button>
        <el-button v-if="CODE_CENTER_ALLOW_EDIT" text :icon="EditPen" @click="openAddress">地址</el-button>
      </div>
    </header>

    <!-- 页签 -->
    <nav class="zz-code__tabs" role="tablist">
      <button
        v-for="t in TABS"
        :key="t.key"
        type="button"
        role="tab"
        class="zz-code__tab"
        :class="{ 'is-active': tab === t.key }"
        :aria-selected="tab === t.key"
        @click="tab = t.key"
      >{{ t.label }}</button>
    </nav>

    <p v-if="errorText" class="zz-code__alert">{{ errorText }}</p>

    <!-- 会话 -->
    <div v-show="tab === 'session'" class="zz-code__body">
      <div class="zz-code__form">
        <label class="zz-code__field">
          <span>节点</span>
          <select v-model="connectForm.nodeId">
            <option value="">（默认取第一个节点）</option>
            <option v-for="n in nodes" :key="n.nodeId" :value="n.nodeId">{{ n.nodeName }} · {{ n.status }}</option>
          </select>
        </label>
        <label class="zz-code__field">
          <span>设备名</span>
          <input v-model="connectForm.deviceName" placeholder="手机 · 编程中心" />
        </label>
        <el-button type="primary" :loading="connecting" @click="doConnect">连接会话</el-button>
      </div>

      <div v-if="!sessions.length" class="zz-code__empty">
        还没有会话。先到「节点」页签注册一个节点，再回来连接。
      </div>
      <ul v-else class="zz-code__list">
        <li v-for="s in sessions" :key="s.id" class="zz-code__row">
          <div class="zz-code__row-main">
            <strong>{{ s.deviceName || s.deviceId }}</strong>
            <span class="zz-code__muted">节点 {{ s.nodeId }}</span>
          </div>
          <div class="zz-code__row-meta">
            <span class="zz-code__tag" :class="s.status === 'connected' ? 'is-ok' : 'is-muted'">{{ s.status }}</span>
            <span class="zz-code__muted">{{ fmtTime(s.createdAt) }}</span>
            <el-button text size="small" @click="doDisconnect(s.id)">断开</el-button>
          </div>
        </li>
      </ul>
    </div>

    <!-- 节点 -->
    <div v-show="tab === 'node'" class="zz-code__body">
      <div class="zz-code__form">
        <label class="zz-code__field">
          <span>节点名</span>
          <input v-model="nodeForm.nodeName" placeholder="Mac" />
        </label>
        <label class="zz-code__field">
          <span>平台</span>
          <input v-model="nodeForm.platform" placeholder="macOS" />
        </label>
        <label class="zz-code__field">
          <span>位置</span>
          <input v-model="nodeForm.location" placeholder="本地" />
        </label>
        <el-button type="primary" :loading="registering" @click="doRegisterNode">注册节点</el-button>
      </div>

      <div v-if="!nodes.length" class="zz-code__empty">还没有节点。注册后这里会显示在线状态和最后心跳。</div>
      <ul v-else class="zz-code__list">
        <li v-for="n in nodes" :key="n.nodeId" class="zz-code__row">
          <div class="zz-code__row-main">
            <strong>{{ n.nodeName }}</strong>
            <span class="zz-code__muted">{{ n.nodeId }} · {{ n.platform }} · {{ n.location }}</span>
          </div>
          <div class="zz-code__row-meta">
            <span class="zz-code__tag" :class="n.status === 'online' ? 'is-ok' : 'is-muted'">{{ n.status }}</span>
            <span class="zz-code__muted">心跳 {{ fmtTime(n.lastHeartbeat) }}</span>
          </div>
        </li>
      </ul>
    </div>

    <!-- 任务 -->
    <div v-show="tab === 'task'" class="zz-code__body">
      <div class="zz-code__form">
        <label class="zz-code__field">
          <span>标题</span>
          <input v-model="taskForm.title" placeholder="例如：跑一遍 npm test" />
        </label>
        <label class="zz-code__field">
          <span>命令</span>
          <input v-model="taskForm.command" placeholder="npm test" />
        </label>
        <label class="zz-code__field">
          <span>工作目录</span>
          <input v-model="taskForm.workdir" placeholder="/Users/kk/AI_Workspace/zezong-zhiguan/web" />
        </label>
        <label class="zz-code__field">
          <span>优先级</span>
          <select v-model.number="taskForm.priority">
            <option :value="0">低</option>
            <option :value="1">普通</option>
            <option :value="2">高</option>
            <option :value="3">紧急</option>
          </select>
        </label>
        <el-button type="primary" :loading="creating" @click="doCreateTask()">创建任务</el-button>
      </div>

      <div v-if="!tasks.length" class="zz-code__empty">还没有任务。创建后可以在这里暂停 / 恢复 / 取消。</div>
      <ul v-else class="zz-code__list">
        <li v-for="t in tasks" :key="t.taskId" class="zz-code__row">
          <div class="zz-code__row-main">
            <strong>{{ t.title }}</strong>
            <span class="zz-code__muted">{{ t.command || '无命令' }}{{ t.workdir ? ` · ${t.workdir}` : '' }}</span>
          </div>
          <div class="zz-code__row-meta">
            <span class="zz-code__tag" :class="{
              'is-ok': t.status === 'completed',
              'is-warn': t.status === 'running' || t.status === 'paused',
              'is-bad': t.status === 'failed',
              'is-muted': t.status === 'pending' || t.status === 'cancelled',
            }">{{ t.status }}</span>
            <span class="zz-code__muted">{{ fmtTime(t.createdAt) }}</span>
            <el-button v-if="t.status === 'running'" text size="small" @click="doTaskAction('pause', t.taskId)">暂停</el-button>
            <el-button v-if="t.status === 'paused'" text size="small" @click="doTaskAction('resume', t.taskId)">恢复</el-button>
            <el-button v-if="['pending', 'running', 'paused'].includes(t.status)" text size="small" type="danger" @click="doTaskAction('cancel', t.taskId)">取消</el-button>
          </div>
        </li>
      </ul>
    </div>

    <!-- 终端 -->
    <div v-show="tab === 'terminal'" class="zz-code__body zz-code__body--terminal">
      <p class="zz-code__tip">
        命令会以「任务」形式提交给 ZZCoder 后端（不会在本机直接执行 shell，避免终端暴露到公网）。
        提交后自动跳到「任务」页签。
      </p>
      <Terminal ref="terminalRef" prompt="coder › " placeholder="输入命令，回车提交为任务" @command="onTerminalCommand" />
    </div>

    <!-- OpenChamber -->
    <div v-show="tab === 'chamber'" class="zz-code__body zz-code__body--frame">
      <div class="zz-code__frame-bar">
        <span class="zz-code__muted">{{ iframeMsg || iframeSrc }}</span>
        <div>
          <el-button text size="small" :icon="Refresh" @click="loadFrame">重新加载</el-button>
          <el-button text size="small" :icon="FullScreen" @click="openExternal">新窗口</el-button>
        </div>
      </div>
      <div class="zz-code__frame-wrap">
        <div v-if="iframeLoading || iframeError" class="zz-code__frame-state" :class="{ 'is-error': iframeError }">
          <Loading v-if="iframeLoading" class="zz-code__spin" />
          <Warning v-else />
          <span>{{ iframeError ? (iframeMsg || '连接失败') : '正在连接 OpenChamber…' }}</span>
        </div>
        <iframe
          :key="frameKey"
          :src="iframeSrc"
          title="OpenChamber"
          class="zz-code__frame"
          allow="clipboard-read; clipboard-write; fullscreen; camera; microphone"
          referrerpolicy="same-origin"
          @load="onFrameLoad"
          @error="onFrameError"
        />
      </div>
    </div>

    <!-- 地址设置 -->
    <el-dialog v-model="editOpen" title="编程中心地址" width="min(92vw, 520px)" align-center>
      <p class="zz-code__tip">
        默认走同域反代：工作台 API <code>/zzcoder-api</code>、OpenChamber <code>/code/</code>。
        手机联调可临时指向局域网地址（如 <code>http://192.168.1.51:8770</code>），只存本机浏览器。
      </p>
      <label class="zz-code__field zz-code__field--block">
        <span>工作台 API</span>
        <input v-model="draftApi" placeholder="/zzcoder-api 或 http://192.168.1.51:8770" />
      </label>
      <label class="zz-code__field zz-code__field--block">
        <span>OpenChamber</span>
        <input v-model="draftUrl" placeholder="/code/ 或 http://192.168.1.51:3000/" />
      </label>
      <template #footer>
        <el-button v-if="isCustom" @click="resetAddress">恢复默认</el-button>
        <el-button @click="editOpen = false">取消</el-button>
        <el-button type="primary" @click="saveAddress">保存并重连</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.zz-code {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--zz-page-bg);
  color: var(--zz-text);
}

/* 顶栏 */
.zz-code__bar {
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

.zz-code__title {
  display: flex;
  align-items: center;
  gap: var(--zz-space-8);
  font-size: var(--zz-fs-14);
  min-width: 0;
}

.zz-code__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--zz-muted-text);
  flex: 0 0 auto;
}

.zz-code__dot.is-online { background: var(--zz-success-text); }
.zz-code__dot.is-offline { background: var(--zz-danger); }
.zz-code__dot.is-unknown { background: var(--zz-warn-text); }

.zz-code__hint {
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.zz-code__actions {
  display: flex;
  align-items: center;
  gap: var(--zz-space-4);
  flex: 0 0 auto;
}

.zz-code__actions :deep(.el-button) { min-height: var(--zz-tap-min); }

/* 页签 */
.zz-code__tabs {
  display: flex;
  align-items: stretch;
  gap: var(--zz-space-4);
  padding: 0 var(--zz-page-pad-x);
  background: #fff;
  border-bottom: 1px solid var(--zz-border);
  overflow-x: auto;
  flex: 0 0 auto;
  -webkit-overflow-scrolling: touch;
}

.zz-code__tab {
  appearance: none;
  border: 0;
  background: transparent;
  min-height: 40px;
  padding: 0 var(--zz-space-12);
  font-size: var(--zz-fs-13);
  color: var(--zz-text-secondary);
  border-bottom: 2px solid transparent;
  white-space: nowrap;
  cursor: pointer;
}

.zz-code__tab.is-active {
  color: var(--zz-primary);
  border-bottom-color: var(--zz-primary);
  font-weight: 500;
}

/* 内容区 */
.zz-code__body {
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  padding: var(--zz-space-12) var(--zz-page-pad-x);
  -webkit-overflow-scrolling: touch;
}

.zz-code__body--terminal {
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-8);
  padding-bottom: var(--zz-space-12);
}

.zz-code__body--terminal :deep(.zz-terminal) {
  flex: 1 1 auto;
  min-height: 240px;
  border: 1px solid var(--zz-border);
  border-radius: 2px;
}

.zz-code__body--frame {
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-8);
  padding-bottom: var(--zz-space-12);
}

.zz-code__alert {
  margin: 0;
  padding: var(--zz-space-8) var(--zz-page-pad-x);
  background: rgba(255, 77, 79, 0.08);
  border-bottom: 1px solid rgba(255, 77, 79, 0.24);
  color: var(--zz-danger);
  font-size: var(--zz-fs-13);
}

/* 表单 */
.zz-code__form {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: var(--zz-space-8);
  padding: var(--zz-space-12);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 2px;
  margin-bottom: var(--zz-space-12);
}

.zz-code__field {
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-4);
  font-size: var(--zz-fs-12);
  color: var(--zz-text-secondary);
  min-width: 120px;
  flex: 1 1 140px;
}

.zz-code__field--block { margin-bottom: var(--zz-space-12); }

.zz-code__field input,
.zz-code__field select {
  height: 32px;
  padding: 0 var(--zz-space-8);
  border: 1px solid var(--zz-border);
  border-radius: 2px;
  background: #fff;
  color: var(--zz-text);
  font-size: var(--zz-fs-13);
  min-width: 0;
}

.zz-code__field input:focus,
.zz-code__field select:focus {
  outline: none;
  border-color: var(--zz-primary);
}

/* 列表 */
.zz-code__list {
  list-style: none;
  margin: 0;
  padding: 0;
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 2px;
}

.zz-code__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--zz-space-12);
  min-height: var(--row-h, 48px);
  padding: var(--zz-space-8) var(--zz-space-12);
  border-bottom: 1px solid var(--zz-border);
}

.zz-code__row:last-child { border-bottom: 0; }

.zz-code__row-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.zz-code__row-main strong {
  font-size: var(--zz-fs-14);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.zz-code__row-meta {
  display: flex;
  align-items: center;
  gap: var(--zz-space-8);
  flex: 0 0 auto;
  font-size: var(--zz-fs-12);
}

.zz-code__muted {
  color: var(--zz-text-secondary);
  font-size: var(--zz-fs-12);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.zz-code__tag {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 var(--zz-space-8);
  border-radius: 2px;
  font-size: var(--zz-fs-12);
}

.zz-code__tag.is-ok { background: var(--zz-success-bg); color: var(--zz-success-text); }
.zz-code__tag.is-warn { background: var(--zz-warn-bg); color: var(--zz-warn-text); }
.zz-code__tag.is-bad { background: rgba(255, 77, 79, 0.12); color: var(--zz-danger); }
.zz-code__tag.is-muted { background: var(--zz-muted-bg); color: var(--zz-muted-text); }

.zz-code__empty {
  padding: var(--zz-space-24) var(--zz-space-12);
  text-align: center;
  color: var(--zz-text-secondary);
  font-size: var(--zz-fs-13);
  background: #fff;
  border: 1px dashed var(--zz-border);
  border-radius: 2px;
}

.zz-code__tip {
  margin: 0 0 var(--zz-space-8);
  font-size: var(--zz-fs-13);
  color: var(--zz-text-secondary);
  line-height: 1.6;
}

.zz-code__tip code {
  background: var(--zz-head-bg);
  padding: 2px 6px;
  border-radius: 2px;
  color: var(--zz-primary);
  font-size: var(--zz-fs-12);
}

/* iframe */
.zz-code__frame-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--zz-space-8);
  font-size: var(--zz-fs-12);
  min-height: 32px;
}

.zz-code__frame-wrap {
  position: relative;
  flex: 1 1 auto;
  min-height: 320px;
  border: 1px solid var(--zz-border);
  border-radius: 2px;
  background: #fff;
  overflow: hidden;
}

.zz-code__frame {
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
}

.zz-code__frame-state {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--zz-space-8);
  padding: var(--zz-space-16);
  text-align: center;
  font-size: var(--zz-fs-13);
  color: var(--zz-text-secondary);
  background: #fff;
  z-index: 1;
}

.zz-code__frame-state.is-error { color: var(--zz-danger); }

.zz-code__spin { animation: zz-code-spin 1s linear infinite; }

@keyframes zz-code-spin {
  to { transform: rotate(360deg); }
}

@media (max-width: 1023px) {
  .zz-code__field input,
  .zz-code__field select { height: var(--zz-tap-min); }
  .zz-code__tab { min-height: var(--zz-tap-min); }
}
</style>
