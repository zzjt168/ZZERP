import { defineStore } from 'pinia';
import { nextTick } from 'vue';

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
          title: meta.title,
          name: meta.cacheName,
          affix: !!meta.affix,
        });
      }
      if (meta.cacheName && !this.cached.includes(meta.cacheName)) this.cached.push(meta.cacheName);
    },
    _uncache(tab) {
      this.cached = this.cached.filter((n) => n !== tab.name);
    },
    /** 关闭一个标签；返回应跳转的 path（关闭的是当前页时），否则 null */
    close(path, activePath) {
      const idx = this.tabs.findIndex((t) => t.path === path);
      if (idx < 0 || this.tabs[idx].affix) return null;
      const [tab] = this.tabs.splice(idx, 1);
      this._uncache(tab);
      delete this.keys[path];
      if (path !== activePath) return null;
      const next = this.tabs[idx] || this.tabs[idx - 1];
      return next ? next.path : '/';
    },
    closeOthers(path) {
      const keep = [];
      for (const t of this.tabs) {
        if (t.affix || t.path === path) keep.push(t);
        else this._uncache(t);
      }
      this.tabs = keep;
      this.keys = {};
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
