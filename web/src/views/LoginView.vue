<script setup>
import { onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { fetchLoginChoices } from '@/api/auth';
import { useAuthStore } from '@/stores/auth';
import { LEGACY_URL } from '@/config/legacy';
import logo from '../../../zezong/static/brand/zezong-logo.png';

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const choices = ref([]);
const requirePassword = ref(false);
const account = ref('');
const password = ref('');
const busy = ref(false);
const err = ref('');

onMounted(async () => {
  try {
    const j = await fetchLoginChoices();
    choices.value = j.choices || [];
    requirePassword.value = !!j.require_password;
    const last = localStorage.getItem('zezong_user');
    const hit = choices.value.find((c) => c.name === last);
    account.value = hit ? hit.value : choices.value[0]?.value || '';
  } catch (e) {
    err.value = '无法获取账号列表：' + e.message;
  }
});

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
      <el-select v-model="account" filterable placeholder="选择账号" style="width: 100%">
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
      <div class="zz-login-err">{{ err }}</div>
      <div class="zz-login-legacy">新版试用中 · <a :href="LEGACY_URL">返回旧版</a></div>
    </form>
  </div>
</template>
