import { defineStore } from 'pinia';
import { nextTick } from 'vue';

/** 非响应式：函数不进 pinia state */
const guards = new Map();

export const useTabsStore = defineStore('tabs', {
  state: () => ({
    tabs: [],
    /** keep-alive include：缓存中的组件名 */
    cached: [],
    /** 刷新时改变 key 强制重建组件 */
    keys: {},
  }),
  getters: {
    keyOf: (s) => (path) => `${path}#${s.keys[path] || 0}`,
  },
  actions: {
    ensureHome() {
      if (this.tabs.some((t) => t.path === '/')) return;
      this.tabs.unshift({ path: '/', title: '首页', name: 'Home', affix: true });
      if (!this.cached.includes('Home')) this.cached.push('Home');
    },
    open(route) {
      const meta = route.meta || {};
      if (!meta.title || meta.public) return;
      if (!this.tabs.some((t) => t.path === route.path)) {
        this.tabs.push({
          path: route.path,
          title: typeof meta.title === 'function' ? meta.title(route) : meta.title,
          name: meta.cacheName,
          affix: !!meta.affix,
          legacy: meta.legacy || null,
        });
      }
      if (meta.cacheName && !this.cached.includes(meta.cacheName)) this.cached.push(meta.cacheName);
    },
    /** 同一组件（如销售订单编辑）可开多个标签；只要还有标签在用该组件名，就不能把名字从 keep-alive include 里摘掉，否则其它标签的缓存会被一并销毁 */
    _uncache(tab) {
      if (this.tabs.some((t) => t !== tab && t.name === tab.name)) return;
      this.cached = this.cached.filter((n) => n !== tab.name);
    },
    setTitle(path, title) {
      const tab = this.tabs.find((t) => t.path === path);
      if (tab && title) tab.title = title;
    },
    /** 页面登记「关闭前确认」（如有未保存修改）；fn 返回 true/false 或 Promise */
    setGuard(path, fn) {
      if (fn) guards.set(path, fn);
      else guards.delete(path);
    },
    async canClose(path) {
      const fn = guards.get(path);
      return fn ? !!(await fn()) : true;
    },
    /** 关闭一个标签；返回应跳转的 path（关闭的是当前页时），否则 null */
    close(path, activePath) {
      const idx = this.tabs.findIndex((t) => t.path === path);
      if (idx < 0 || this.tabs[idx].affix) return null;
      const [tab] = this.tabs.splice(idx, 1);
      this._uncache(tab);
      // 递增而非删除：同名组件仍在缓存时，重开同一路径必须拿到全新实例而不是旧状态
      this.keys[path] = (this.keys[path] || 0) + 1;
      guards.delete(path);
      if (path !== activePath) return null;
      const next = this.tabs[idx] || this.tabs[idx - 1];
      return next ? next.path : '/';
    },
    closeOthers(path) {
      const dropped = this.tabs.filter((t) => !t.affix && t.path !== path);
      this.tabs = this.tabs.filter((t) => t.affix || t.path === path);
      this.cached = this.cached.filter((n) => this.tabs.some((t) => t.name === n));
      for (const t of dropped) {
        this.keys[t.path] = (this.keys[t.path] || 0) + 1;
        guards.delete(t.path);
      }
    },
    async refresh(path) {
      const tab = this.tabs.find((t) => t.path === path);
      if (!tab) return;
      this._uncache(tab);
      this.keys[path] = (this.keys[path] || 0) + 1;
      await nextTick();
      if (tab.name && !this.cached.includes(tab.name)) this.cached.push(tab.name);
    },
    reset() {
      this.tabs = [];
      this.cached = [];
      this.keys = {};
    },
  },
});
