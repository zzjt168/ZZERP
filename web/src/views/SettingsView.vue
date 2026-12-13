<script>
export default { name: 'Settings' };
</script>

<script setup>
import { reactive, ref } from 'vue';
import A2hsGuide from '@/components/A2hsGuide.vue';
import { useIsWide } from '@/composables/useIsWide';
import { useAuthStore } from '@/stores/auth';
import { isStandalone } from '@/utils/a2hs';
import { useSettingsStore } from '@/stores/settings';
import { FONT_LEVELS } from '@/utils/fontScale';
import { changePassword } from '@/api/auth';
import { passwordErrorField, validatePasswordForm } from '@/api/adapters/account';
import { OPERATOR_PERM } from '@/api/adapters/operator';
import { notifySuccess } from '@/utils/notify';

const settings = useSettingsStore();
const auth = useAuthStore();
const wide = useIsWide();
const standalone = isStandalone();

// 快捷入口：这些页面已在新版里，设置页只给直达链接（权限入口按 erp.operators 显示）
const shortcuts = [
  { key: 'operators', group: '权限', to: '/operators', title: '操作员 / 岗位权限', desc: '账号、岗位分权、重置密码', perm: OPERATOR_PERM },
  { key: 'doc', group: '打印', to: '/settings/doc', title: '单据设置', desc: '含横排打印版式' },
  { key: 'basic', group: '打印', to: '/settings/basic', title: '基础设置', desc: '公司信息、档案、通用选项' },
  { key: 'migrate', group: '打印', to: '/settings/migrate', title: '跨账套迁移及打印模板', desc: '打印模板与账套迁移' },
];
const visibleShortcuts = () => shortcuts.filter((x) => !x.perm || auth.can(x.perm));

const pwd = reactive({ old: '', next: '', confirm: '' });
const pwdBusy = ref(false);
const pwdErr = reactive({ field: '', message: '' });
const pwdDone = ref(false);

async function submitPassword() {
  pwdDone.value = false;
  pwdErr.field = '';
  pwdErr.message = '';
  const v = validatePasswordForm(pwd);
  if (!v.ok) {
    pwdErr.field = v.field;
    pwdErr.message = v.message;
    return;
  }
  pwdBusy.value = true;
  try {
    const j = await changePassword(pwd.old, pwd.next.trim());
    if (!j || !j.ok) throw Object.assign(new Error((j && j.error) || '修改失败'), { status: 0 });
    pwd.old = '';
    pwd.next = '';
    pwd.confirm = '';
    pwdDone.value = true;
    notifySuccess('密码已修改，下次登录用新密码');
  } catch (e) {
    pwdErr.field = passwordErrorField(e);
    pwdErr.message = (e && e.message) || '修改失败';
  } finally {
    pwdBusy.value = false;
  }
}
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

    <section class="st-sec" data-st-password>
      <h3 class="st-h">修改我的密码</h3>
      <p v-if="!auth.passwordEnabled" class="zz-page-hint" data-st-pwd-off>当前系统未启用登录密码，无需修改。</p>
      <form v-else class="st-form" autocomplete="off" @submit.prevent="submitPassword">
        <label class="st-field">
          <span>旧密码</span>
          <el-input v-model="pwd.old" type="password" show-password autocomplete="current-password" data-st-pwd="old" :class="{ 'is-err': pwdErr.field === 'old' }" />
        </label>
        <label class="st-field">
          <span>新密码</span>
          <el-input v-model="pwd.next" type="password" show-password autocomplete="new-password" placeholder="至少 6 位" data-st-pwd="next" :class="{ 'is-err': pwdErr.field === 'next' }" />
        </label>
        <label class="st-field">
          <span>确认新密码</span>
          <el-input v-model="pwd.confirm" type="password" show-password autocomplete="new-password" data-st-pwd="confirm" :class="{ 'is-err': pwdErr.field === 'confirm' }" />
        </label>
        <p v-if="pwdErr.message" class="st-err" data-st-pwd-err role="alert">{{ pwdErr.message }}</p>
        <p v-else-if="pwdDone" class="st-ok" data-st-pwd-ok>密码已修改，下次登录用新密码。</p>
        <el-button type="primary" native-type="submit" :loading="pwdBusy" data-st-pwd-submit>修改密码</el-button>
      </form>
    </section>

    <section class="st-sec" data-st-shortcuts>
      <h3 class="st-h">权限与打印</h3>
      <div class="st-links">
        <router-link v-for="x in visibleShortcuts()" :key="x.key" :to="x.to" class="st-link" :data-st-link="x.key">
          <i>{{ x.group }}</i>
          <b>{{ x.title }}</b>
          <span>{{ x.desc }}</span>
        </router-link>
      </div>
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
.st-form { display: flex; flex-direction: column; gap: var(--zz-space-12); max-width: 360px; align-items: flex-start; }
.st-form .el-input { width: 100%; }
.st-field { display: flex; flex-direction: column; gap: var(--zz-space-4); width: 100%; font-size: var(--zz-fs-14); color: var(--zz-text-secondary); }
.st-field .is-err :deep(.el-input__wrapper) { box-shadow: 0 0 0 1px var(--zz-danger, #f56c6c) inset; }
.st-err { margin: 0; font-size: var(--zz-fs-14); color: var(--zz-danger, #f56c6c); }
.st-ok { margin: 0; font-size: var(--zz-fs-14); color: var(--zz-success, #67c23a); }
.st-links { display: flex; flex-wrap: wrap; gap: var(--zz-space-12); }
.st-link {
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-4);
  min-width: 200px;
  min-height: var(--zz-tap-min);
  padding: var(--zz-space-12) var(--zz-space-16);
  text-decoration: none;
  color: var(--zz-text);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 4px;
  touch-action: manipulation;
}
.st-link:active { background: var(--zz-tap-active-bg); }
.st-link i { font-style: normal; font-size: var(--zz-fs-12); color: var(--zz-primary); }
.st-link span { font-size: var(--zz-fs-14); color: var(--zz-text-secondary); }
</style>
