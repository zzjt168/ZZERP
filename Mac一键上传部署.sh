#!/usr/bin/env bash
# ============================================================
# ZZERP 编程中心 · Mac 一键上传并部署（自包含，补丁已内嵌）
# 用法：把本文件放到 ZZERP 项目根目录，执行： bash Mac一键上传部署.sh
# 作用：应用补丁 → commit → push 到 GitHub → 构建前端 → 部署到 VPS(123.207.244.17)
# 前提：① Mac 上仓库已配置 GitHub 写权限；② ~/.ssh/config 有 vps-cn 别名。
# 安全：只推 web 前端，明确不动数据库 / 管家婆 / 后端代码（PUSH_DB=0, SYNC_CODE=0）。
# ============================================================
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "==> 0/6 前置检查"
command -v git >/dev/null || { echo "需要 git"; exit 1; }
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "请在 ZZERP 仓库根目录执行"; exit 1; }

# 把内嵌补丁写到临时文件
PATCH="$(mktemp /tmp/zz_code_center.XXXXXX.patch)"
trap 'rm -f "$PATCH"' EXIT
cat > "$PATCH" <<'ZZ_PATCH_EOF'
diff --git a/web/src/config/codeCenter.js b/web/src/config/codeCenter.js
new file mode 100644
index 0000000..e27eff8
--- /dev/null
+++ b/web/src/config/codeCenter.js
@@ -0,0 +1,34 @@
+// 编程中心（OpenChamber Web UI）的嵌入地址。
+//
+// 默认走同域反代 `/code/`：nginx 把 /code/ 反代到 Mac 上运行的 OpenChamber（:3000），
+// 这样 iframe 与 ERP 同源，天然满足 OpenChamber 的 frame-ancestors 'self' 限制，
+// 且登录态/cookie 稳定。详见根目录方案书附录。
+//
+// 也可用构建期变量覆盖，例如指向独立域名或隧道地址：
+//   VITE_CODE_CENTER_URL=https://code.example.com/ npm run build
+// 若用独立域名，需在 Mac 侧设置 OPENCHAMBER_FRAME_ANCESTORS=https://cn.zzjt.net:8443
+export const CODE_CENTER_URL = import.meta.env.VITE_CODE_CENTER_URL || '/code/';
+
+// 是否在页面内显示可手动改写地址的入口（默认开，方便施工期调试；稳定后可关）
+export const CODE_CENTER_ALLOW_EDIT = import.meta.env.VITE_CODE_CENTER_ALLOW_EDIT !== '0';
+
+// 本地存储 key：用户在页面里临时改的地址只存本机，不写仓库、不进配置
+const LS_KEY = 'zz:code-center-url';
+
+/** 读取当前生效地址：本机覆盖优先，其次构建期配置 */
+export function getCodeCenterUrl() {
+  try {
+    const saved = localStorage.getItem(LS_KEY);
+    if (saved) return saved;
+  } catch (_) { /* 无痕模式等场景忽略 */ }
+  return CODE_CENTER_URL;
+}
+
+/** 保存本机覆盖地址；传空串恢复默认 */
+export function setCodeCenterUrl(url) {
+  try {
+    const v = (url || '').trim();
+    if (v) localStorage.setItem(LS_KEY, v);
+    else localStorage.removeItem(LS_KEY);
+  } catch (_) { /* 忽略存储失败 */ }
+}
diff --git a/web/src/config/menu.js b/web/src/config/menu.js
index eef8600..c3b82c8 100644
--- a/web/src/config/menu.js
+++ b/web/src/config/menu.js
@@ -320,6 +320,7 @@ export const menuConfig = [
       it('smart_sales', '销售作战'), it('smart_payroll', '人效薪酬'),
     ]),
     col('决策组织', [it('smart_ai_center', 'AI组织中枢'), it('smart_cash', '资金风控'), it('smart_command', '司令台'), it('smart_org', '组织人才')]),
+    col('编程提效', [{ id: 'smart_code', title: '编程中心', legacy: '', view: true, path: '/smart/code', name: 'SmartCode' }]),
     col('快捷入口', [it('smart_msg', '消息'), it('smart_fund_turn', '资金周转'), it('smart_help', '帮助'), it('absorb_gjp', '吸收管家婆')]),
   ], { crumb: 'AI智管' }),
 ];
diff --git a/web/src/layouts/Layout.vue b/web/src/layouts/Layout.vue
index 70562d5..eb2df0e 100644
--- a/web/src/layouts/Layout.vue
+++ b/web/src/layouts/Layout.vue
@@ -21,7 +21,7 @@ const tabs = useTabsStore();
 tabs.ensureHome();
 const route = useRoute();
 useMenuStore().load();
-// 窄屏的六个 Tab 根页与功能分组页自带页头（管家婆 iShop 式）：壳层顶栏 / 标签条让位
+// 窄屏的七个 Tab 根页与功能分组页自带页头（管家婆 iShop 式）：壳层顶栏 / 标签条让位
 const own = computed(() => !wide.value && hasOwnHeader(route.path));
 
 // 全局快捷键（F1 新增 / F2 保存 / F5 刷新本标签数据 / Esc）；只在登录后的壳层里生效
diff --git a/web/src/layouts/bottomTabs.js b/web/src/layouts/bottomTabs.js
index ddd13e8..87a9354 100644
--- a/web/src/layouts/bottomTabs.js
+++ b/web/src/layouts/bottomTabs.js
@@ -1,4 +1,4 @@
-// 手机 / 平板窄屏的应用内底部 Tab：首页 / 客户 / 商品 / 报表 / 沟通 / 我的（其余对标管家婆 iShop，「沟通」= 今日汇报 + 同事私信；纯数据 + 纯函数，可 node --test）。
+// 手机 / 平板窄屏的应用内底部 Tab：首页 / 客户 / 商品 / 报表 / 沟通 / coder / 我的（其余对标管家婆 iShop，「沟通」= 今日汇报 + 同事私信；「coder」= 编程中心，嵌入 OpenChamber 连本机 Qwen3 干活；纯数据 + 纯函数，可 node --test）。
 // ≥1024 不渲染；开单、详情等全屏编辑页不显示（那里已有固定的保存栏，不叠两条底栏）。
 
 export const BOTTOM_TABS = [
@@ -7,6 +7,7 @@ export const BOTTOM_TABS = [
   { key: 'goods', label: '商品', to: '/goods', match: (p) => p === '/goods' || p.startsWith('/goods/') },
   { key: 'report', label: '报表', to: '/reports', match: (p) => p === '/reports' || p === '/m/group/reports' },
   { key: 'chat', label: '沟通', to: '/chat', match: (p) => p === '/chat' || p.startsWith('/chat/') },
+  { key: 'coder', label: 'coder', to: '/smart/code', match: (p) => p === '/smart/code' || p.startsWith('/smart/code/') },
   { key: 'me', label: '我的', to: '/me', match: (p) => p === '/me' || p.startsWith('/settings') || /^\/m\/group\/(archive|settings|service)\/?$/.test(p) },
 ];
 
@@ -23,8 +24,8 @@ export function hidesBottomTabs(meta) {
   return typeof name === 'string' && name.endsWith('Edit');
 }
 
-/** 窄屏下自带页头的页面（首页 / 客户 / 供应商 / 商品 / 报表中心 / 沟通 / 我的 / 功能分组）：壳层顶栏与标签条让位 */
-const OWN_HEADER = /^(\/|\/customers|\/suppliers|\/goods|\/reports|\/me|\/chat|\/chat\/report|\/chat\/dm\/[^/]+|\/m\/group\/[a-z_]+)\/?$/;
+/** 窄屏下自带页头的页面（首页 / 客户 / 供应商 / 商品 / 报表中心 / 沟通 / 编程中心 / 我的 / 功能分组）：壳层顶栏与标签条让位 */
+const OWN_HEADER = /^(\/|\/customers|\/suppliers|\/goods|\/reports|\/me|\/chat|\/chat\/report|\/chat\/dm\/[^/]+|\/smart\/code|\/m\/group\/[a-z_]+)\/?$/;
 export function hasOwnHeader(path) {
   return OWN_HEADER.test(String(path || '/'));
 }
diff --git a/web/src/layouts/bottomTabs.test.js b/web/src/layouts/bottomTabs.test.js
index 7bb05ea..d1c2ca6 100644
--- a/web/src/layouts/bottomTabs.test.js
+++ b/web/src/layouts/bottomTabs.test.js
@@ -2,9 +2,9 @@ import test from 'node:test';
 import assert from 'node:assert/strict';
 import { BOTTOM_TABS, activeTab, hasOwnHeader, hidesBottomTabs } from './bottomTabs.js';
 
-test('底部 Tab 恰好六个：首页 / 客户 / 商品 / 报表 / 沟通 / 我的（沟通插在报表与我的之间）', () => {
-  assert.deepEqual(BOTTOM_TABS.map((t) => t.label), ['首页', '客户', '商品', '报表', '沟通', '我的']);
-  assert.deepEqual(BOTTOM_TABS.map((t) => t.to), ['/', '/customers', '/goods', '/reports', '/chat', '/me']);
+test('底部 Tab 七个：首页 / 客户 / 商品 / 报表 / 沟通 / coder / 我的（coder 插在沟通与我的之间）', () => {
+  assert.deepEqual(BOTTOM_TABS.map((t) => t.label), ['首页', '客户', '商品', '报表', '沟通', 'coder', '我的']);
+  assert.deepEqual(BOTTOM_TABS.map((t) => t.to), ['/', '/customers', '/goods', '/reports', '/chat', '/smart/code', '/me']);
 });
 
 test('activeTab 按路径高亮；首页只在 / 与四宫格分组页高亮；未知路径无高亮', () => {
@@ -19,6 +19,8 @@ test('activeTab 按路径高亮；首页只在 / 与四宫格分组页高亮；
   assert.equal(activeTab('/chat'), 'chat');
   assert.equal(activeTab('/chat/report'), 'chat');
   assert.equal(activeTab('/chat/dm/%E5%88%98%E6%AF%85'), 'chat');
+  assert.equal(activeTab('/smart/code'), 'coder');
+  assert.equal(activeTab('/smart/code/x'), 'coder');
   assert.equal(activeTab('/me'), 'me');
   assert.equal(activeTab('/settings'), 'me');
   assert.equal(activeTab('/m/group/archive'), 'me');
@@ -36,7 +38,7 @@ test('全屏编辑页（cacheName 以 Edit 结尾）隐藏底部 Tab，避免与
   assert.equal(hidesBottomTabs(undefined), false);
 });
 
-test('自带页头的页面：六个 Tab 根页 + 功能分组页；其余页保留壳层顶栏', () => {
-  for (const p of ['/', '/customers', '/suppliers', '/goods', '/reports', '/me', '/chat', '/chat/report', '/chat/dm/%E5%88%98%E6%AF%85', '/m/group/sales', '/m/group/reports']) assert.equal(hasOwnHeader(p), true, p);
+test('自带页头的页面：七个 Tab 根页 + 功能分组页；其余页保留壳层顶栏', () => {
+  for (const p of ['/', '/customers', '/suppliers', '/goods', '/reports', '/me', '/chat', '/chat/report', '/chat/dm/%E5%88%98%E6%AF%85', '/smart/code', '/m/group/sales', '/m/group/reports']) assert.equal(hasOwnHeader(p), true, p);
   for (const p of ['/sales/orders', '/goods/combo', '/reports/customer-recon', '/settings', '/stock']) assert.equal(hasOwnHeader(p), false, p);
 });
diff --git a/web/src/layouts/components/BottomTabBar.vue b/web/src/layouts/components/BottomTabBar.vue
index c75ad29..30e5d79 100644
--- a/web/src/layouts/components/BottomTabBar.vue
+++ b/web/src/layouts/components/BottomTabBar.vue
@@ -1,8 +1,8 @@
 <script setup>
-// 应用内底部 Tab（<1024，管家婆 iShop 同款）：首页 / 客户 / 商品 / 报表 / 沟通 / 我的。放在 .zz-main 末尾（不盖内容），适配刘海屏安全区。
+// 应用内底部 Tab（<1024，管家婆 iShop 同款）：首页 / 客户 / 商品 / 报表 / 沟通 / coder / 我的。放在 .zz-main 末尾（不盖内容），适配刘海屏安全区。
 import { computed } from 'vue';
 import { useRoute, useRouter } from 'vue-router';
-import { Goods, Grid, DataLine, User, Avatar, ChatDotRound } from '@element-plus/icons-vue';
+import { Goods, Grid, DataLine, User, Avatar, ChatDotRound, MagicStick } from '@element-plus/icons-vue';
 import { BOTTOM_TABS, activeTab, hidesBottomTabs } from '../bottomTabs';
 import { usePoll } from '@/composables/usePoll';
 import { useChatStore } from '@/stores/chat';
@@ -10,7 +10,7 @@ import { useChatStore } from '@/stores/chat';
 const route = useRoute();
 const router = useRouter();
 
-const ICONS = { home: Grid, customer: User, goods: Goods, report: DataLine, chat: ChatDotRound, me: Avatar };
+const ICONS = { home: Grid, customer: User, goods: Goods, report: DataLine, chat: ChatDotRound, coder: MagicStick, me: Avatar };
 const chat = useChatStore();
 const badgeOf = (key) => (key === 'chat' && chat.total ? (chat.total > 99 ? '99+' : String(chat.total)) : '');
 chat.refresh();
diff --git a/web/src/router/index.js b/web/src/router/index.js
index 1bd1e87..dadb830 100644
--- a/web/src/router/index.js
+++ b/web/src/router/index.js
@@ -40,6 +40,7 @@ for (const k of Object.keys(SMART_BOARDS)) realViews[SMART_BOARDS[k].routeName]
 Object.assign(realViews, {
   SmartTodo: () => import('@/views/SmartTodo.vue'),
   SmartReport: () => import('@/views/SmartReport.vue'),
+  SmartCode: () => import('@/views/ProgrammingCenter.vue'),
   SmartAiOrder: () => import('@/views/AiOrder.vue'),
   SvcGuide: () => import('@/views/Onboarding.vue'),
   AbsorbGjp: () => import('@/views/AbsorbGjp.vue'),
diff --git a/web/src/views/ProgrammingCenter.vue b/web/src/views/ProgrammingCenter.vue
new file mode 100644
index 0000000..b8846f2
--- /dev/null
+++ b/web/src/views/ProgrammingCenter.vue
@@ -0,0 +1,148 @@
+<script setup>
+// 编程中心：嵌入 OpenChamber Web UI（编码 Agent 的可视化工作台）。
+// 纯新增页面，不改动任何现有 ERP 逻辑；iframe 独立沙箱，关闭标签即卸载，不影响其它页。
+// 地址规则见 config/codeCenter.js：默认同域 /code/ 反代，可用本机覆盖或 VITE_CODE_CENTER_URL 改。
+defineOptions({ name: 'SmartCode' });
+import { computed, ref } from 'vue';
+import { Refresh, EditPen, FullScreen } from '@element-plus/icons-vue';
+import { getCodeCenterUrl, setCodeCenterUrl, CODE_CENTER_ALLOW_EDIT, CODE_CENTER_URL } from '@/config/codeCenter';
+
+const src = ref(getCodeCenterUrl());
+const frameKey = ref(0);
+const editOpen = ref(false);
+const draft = ref(src.value);
+const isCustom = computed(() => src.value !== CODE_CENTER_URL);
+
+function reload() {
+  frameKey.value += 1;
+}
+function openExternal() {
+  window.open(src.value, '_blank', 'noopener,noreferrer');
+}
+function saveAddress() {
+  const v = (draft.value || '').trim();
+  if (!v) return;
+  setCodeCenterUrl(v);
+  src.value = getCodeCenterUrl();
+  editOpen.value = false;
+  frameKey.value += 1;
+}
+function resetAddress() {
+  setCodeCenterUrl('');
+  src.value = getCodeCenterUrl();
+  draft.value = src.value;
+  editOpen.value = false;
+  frameKey.value += 1;
+}
+</script>
+
+<template>
+  <section class="zz-code-center" aria-label="编程中心">
+    <header class="zz-code-center__bar">
+      <div class="zz-code-center__title">
+        <span class="zz-code-center__dot" :class="{ 'is-custom': isCustom }" aria-hidden="true" />
+        <span>编程中心</span>
+        <span class="zz-code-center__hint">本地 AI 编码工作台</span>
+      </div>
+      <div class="zz-code-center__actions">
+        <el-button text :icon="Refresh" @click="reload">刷新</el-button>
+        <el-button text :icon="EditPen" v-if="CODE_CENTER_ALLOW_EDIT" @click="draft = src; editOpen = true">地址</el-button>
+        <el-button text :icon="FullScreen" @click="openExternal">新窗口</el-button>
+      </div>
+    </header>
+
+    <div class="zz-code-center__body">
+      <iframe
+        :key="frameKey"
+        :src="src"
+        title="编程中心（OpenChamber）"
+        class="zz-code-center__frame"
+        allow="clipboard-read; clipboard-write; fullscreen"
+        referrerpolicy="same-origin"
+      />
+    </div>
+
+    <el-dialog v-model="editOpen" title="编程中心地址" width="min(92vw, 480px)" align-center>
+      <p class="zz-code-center__tip">
+        默认同域 <code>/code/</code>（由服务器反代到本机 OpenChamber）。如需临时指向其它地址，可在此改写，仅保存在本机浏览器。
+      </p>
+      <el-input v-model="draft" placeholder="/code/ 或 https://…" @keyup.enter="saveAddress" />
+      <template #footer>
+        <el-button v-if="isCustom" @click="resetAddress">恢复默认</el-button>
+        <el-button @click="editOpen = false">取消</el-button>
+        <el-button type="primary" @click="saveAddress">保存并加载</el-button>
+      </template>
+    </el-dialog>
+  </section>
+</template>
+
+<style scoped>
+.zz-code-center {
+  display: flex;
+  flex-direction: column;
+  height: 100%;
+  min-height: 0;
+  background: var(--zz-page-bg);
+}
+.zz-code-center__bar {
+  display: flex;
+  align-items: center;
+  justify-content: space-between;
+  gap: var(--zz-space-12);
+  min-height: 40px;
+  padding: 0 var(--zz-page-pad-x);
+  background: var(--zz-head-bg);
+  border-bottom: 1px solid var(--zz-border);
+  flex: 0 0 auto;
+}
+.zz-code-center__title {
+  display: flex;
+  align-items: center;
+  gap: var(--zz-space-8);
+  font-size: var(--zz-fs-14);
+  color: var(--zz-text);
+}
+.zz-code-center__dot {
+  width: 8px;
+  height: 8px;
+  border-radius: 50%;
+  background: var(--zz-success-text);
+}
+.zz-code-center__dot.is-custom {
+  background: var(--zz-warn-text);
+}
+.zz-code-center__hint {
+  font-size: var(--zz-fs-12);
+  color: var(--zz-text-secondary);
+}
+.zz-code-center__actions {
+  display: flex;
+  align-items: center;
+  gap: var(--zz-space-4);
+}
+.zz-code-center__actions :deep(.el-button) {
+  min-height: var(--zz-tap-min);
+}
+.zz-code-center__body {
+  flex: 1 1 auto;
+  min-height: 0;
+  padding: var(--zz-space-12) var(--zz-page-pad-x);
+}
+.zz-code-center__frame {
+  display: block;
+  width: 100%;
+  height: 100%;
+  border: 1px solid var(--zz-border);
+  border-radius: 2px;
+  background: #fff;
+}
+.zz-code-center__tip {
+  margin: 0 0 var(--zz-space-12);
+  font-size: var(--zz-fs-13);
+  color: var(--zz-text-secondary);
+  line-height: 1.6;
+}
+.zz-code-center__tip code {
+  color: var(--zz-primary);
+}
+</style>
ZZ_PATCH_EOF

echo "==> 1/6 校验补丁可干净应用"
if git apply --check "$PATCH" 2>/dev/null; then
  echo "    补丁可应用"
elif git apply --check --reverse "$PATCH" 2>/dev/null; then
  echo "    补丁已应用过，跳过应用"
  SKIP_APPLY=1
else
  echo "    ⚠️ 补丁无法干净应用（本地有冲突改动？）" >&2
  echo "    请先 git status 检查，或用 git stash 暂存本地改动后重试" >&2
  exit 1
fi

if [[ "${SKIP_APPLY:-0}" != "1" ]]; then
  echo "==> 2/6 应用补丁"
  git apply "$PATCH"
  git status --short | sed 's/^/      /'
else
  echo "==> 2/6 跳过应用（已应用过）"
fi

echo "==> 3/6 提交并推送到 GitHub（唯一真源）"
git add web/src/config/codeCenter.js web/src/views/ProgrammingCenter.vue \
         web/src/config/menu.js web/src/router/index.js \
         web/src/layouts/bottomTabs.js web/src/layouts/components/BottomTabBar.vue \
         web/src/layouts/bottomTabs.test.js web/src/layouts/Layout.vue
if git diff --cached --quiet; then
  echo "    无待提交改动（可能已提交），跳过 commit/push"
else
  git commit -m "窄屏底部加 coder 选项卡与编程中心页：iframe 接入 OpenChamber（纯新增，不改现有 ERP 逻辑）"
  echo "    正在 push 到 origin main ..."
  git push origin main
  echo "    ✅ 已推送到 GitHub main"
fi

echo "==> 4/6 构建前端（含 337 项单测）"
bash scripts/build_web.sh --test

echo "==> 5/6 部署到国内主站 vps-cn（123.207.244.17）——只推 web，不动数据库"
ZZERP_TARGET=cn ZZERP_SYNC_CODE=0 ZZERP_PUSH_DB=0 ZZERP_SYNC_WEB=1 \
  bash scripts/deploy_zzerp_dual.sh

echo "==> 6/6 验证线上"
echo "    稍等片刻后访问： https://cn.zzjt.net:8443/web/"
echo
echo "========== 阶段① 完成 =========="
echo "手机端彻底关闭 ERP App 再重开（或清 PWA 缓存），底部「沟通」与「我的」之间应出现 coder。"
echo
echo "注意：此时点 coder 会显示「无法连接」——因为 Mac 侧 OpenChamber + oMLX + 通道尚未打通。"
echo "      接着执行 Mac一键打通Qwen3-Coder.sh 完成阶段②（让 Qwen3 真正干活）。"
