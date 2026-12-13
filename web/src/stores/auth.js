import { defineStore } from 'pinia';
import { TOKEN_KEY, USER_KEY } from '@/api/http';
import * as authApi from '@/api/auth';

// 与旧 gjp_web.js 共用 localStorage 键，同源下登录态互通
export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem(TOKEN_KEY) || '',
    user: localStorage.getItem(USER_KEY) || '',
    dept: '',
    perms: [],
    accountPerms: {},
    passwordEnabled: true,
    verified: false,
  }),
  getters: {
    loggedIn: (s) => !!s.token,
    can: (s) => (p) => s.perms.includes(p),
    // cost_view 显式为 false 才隐藏；旧后端不校验，此处仅作展示层屏蔽
    canViewCost: (s) => s.accountPerms.cost_view !== false,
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
      await this.loadMe();
    },
    async loadMe() {
      const j = await authApi.fetchMe();
      if (!j.ok) throw new Error('未登录');
      this.user = j.user;
      this.dept = j.dept || '';
      this.perms = j.erp_permissions || [];
      this.accountPerms = j.account_perms || {};
      this.passwordEnabled = j.password_enabled !== false;
    },
    /** 刷新页面后用 /api/me 校验 token 是否仍有效（后端会话在内存里，重启即失效） */
    async verify() {
      if (this.verified) return true;
      try {
        await this.loadMe();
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
      this.perms = [];
      this.accountPerms = {};
      this.verified = false;
      localStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    },
  },
});
