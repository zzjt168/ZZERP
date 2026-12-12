import { defineStore } from 'pinia';
import { TOKEN_KEY, USER_KEY } from '@/api/http';
import * as authApi from '@/api/auth';

// 与旧 gjp_web.js 共用 localStorage 键，同源下登录态互通
export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem(TOKEN_KEY) || '',
    user: localStorage.getItem(USER_KEY) || '',
    dept: '',
    verified: false,
  }),
  getters: {
    loggedIn: (s) => !!s.token,
  },
  actions: {
    async login(account, password) {
      const j = await authApi.login(account, password);
      if (!j.ok) throw new Error(j.error || '登录失败');
      this.token = j.token;
      this.user = j.user;
      this.verified = true;
      localStorage.setItem(TOKEN_KEY, j.token);
      sessionStorage.setItem(TOKEN_KEY, j.token);
      localStorage.setItem(USER_KEY, j.user);
    },
    /** 刷新页面后用 /api/me 校验 token 是否仍有效（后端会话在内存里，重启即失效） */
    async verify() {
      if (this.verified) return true;
      try {
        const j = await authApi.fetchMe();
        if (!j.ok) throw new Error('未登录');
        this.user = j.user;
        this.dept = j.dept || '';
        this.verified = true;
        return true;
      } catch (_) {
        this.clear();
        return false;
      }
    },
    // 后端没有 logout 接口，退出 = 清本地会话
    clear() {
      this.token = '';
      this.user = '';
      this.dept = '';
      this.verified = false;
      localStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    },
  },
});
