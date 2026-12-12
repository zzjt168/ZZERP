<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { fetchLoginChoices } from '@/api/auth';
import { useAuthStore } from '@/stores/auth';
import { LEGACY_URL } from '@/config/legacy';
import logo from '../../../zezong/static/brand/zezong-logo.png';

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const CACHE_KEY = 'zezong_login_choices_v1';
const choices = ref([]);
const requirePassword = ref(false);
const account = ref('');
const password = ref('');
const busy = ref(false);
const err = ref('');
const loading = ref(false);
const loadFailed = ref(false);
let retryTimer = null;

function readCache() {
  try {
    const j = JSON.parse(localStorage.getItem(CACHE_KEY) || 'null');
    if (j && Array.isArray(j.choices) && j.choices.length) return j;
  } catch (_) {
    /* 缓存损坏当没有 */
  }
  return null;
}

function apply(j) {
  choices.value = j.choices || [];
  requirePassword.value = !!j.require_password;
  const last = localStorage.getItem('zezong_user');
  const hit = choices.value.find((c) => c.name === last);
  if (!choices.value.some((c) => c.value === account.value)) {
    account.value = hit ? hit.value : choices.value[0]?.value || '';
  }
}

async function loadChoices() {
  if (loading.value) return;
  clearTimeout(retryTimer);
  loading.value = true;
  loadFailed.value = false;
  err.value = '';
  const cached = readCache();
  if (cached && !choices.value.length) apply(cached);
  let lastErr = null;
  for (let i = 0; i < 3; i += 1) {
    try {
      const j = await fetchLoginChoices();
      if (!j || j.ok === false || !(j.choices || []).length) throw new Error('账号列表为空');
      try {
        localStorage.setItem(CACHE_KEY, JSON.stringify({ choices: j.choices, require_password: !!j.require_password }));
      } catch (_) {
        /* 存储满/禁用不影响登录 */
      }
      apply(j);
      loading.value = false;
      return;
    } catch (e) {
      lastErr = e;
      await new Promise((r) => setTimeout(r, 400 * (i + 1)));
    }
  }
  loading.value = false;
  if (!choices.value.length) {
    loadFailed.value = true;
    err.value = '加载失败请重试';
  }
  retryTimer = setTimeout(loadChoices, 8000);
  return lastErr;
}

onMounted(loadChoices);
onBeforeUnmount(() => clearTimeout(retryTimer));

async function submit() {
  if (!account.value || busy.value) return;
  busy.value = true;
  err.value = '';
  try {
    await auth.login(account.value, password.value);
    const to = typeof route.query.redirect === 'string' ? route.query.redirect : '/';
    router.replace(to);
  } catch (e) {
    err.value = e.message || '登录失败';
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <div class="zz-login">
    <form class="zz-login-card" @submit.prevent="submit">
      <div class="zz-login-brand"><img :src="logo" alt="泽众" />泽众智管</div>
      <el-select
        v-model="account"
        filterable
        :loading="loading"
        :placeholder="loadFailed ? '加载失败请重试' : loading && !choices.length ? '正在加载账号…' : '选择账号'"
        :no-data-text="loadFailed ? '加载失败请重试' : '正在加载账号…'"
        style="width: 100%"
        @visible-change="(v) => v && loadFailed && loadChoices()"
      >
        <el-option v-for="c in choices" :key="c.value" :label="c.label" :value="c.value" />
      </el-select>
      <el-input
        v-if="requirePassword"
        v-model="password"
        type="password"
        show-password
        placeholder="密码"
        style="margin-top: 12px"
      />
      <el-button type="primary" native-type="submit" :loading="busy" style="width: 100%; margin-top: 16px">登录</el-button>
      <div class="zz-login-err">
        {{ err }}
        <a v-if="loadFailed" href="#" @click.prevent="loadChoices">点此重试</a>
      </div>
      <div class="zz-login-legacy">新版试用中 · <a :href="LEGACY_URL">回到旧版</a></div>
    </form>
  </div>
</template>
