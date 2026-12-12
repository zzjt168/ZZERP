import { defineStore } from 'pinia';
import { fetchBackendMenu } from '@/api/menu';
import { filterMenuByBackend, menuConfig } from '@/config/menu';

/** 非响应式：进行中的请求（同一账号只取一次） */
let inflight = null;

export const useMenuStore = defineStore('menu', {
  state: () => ({ navs: null, ready: false }),
  getters: {
    groups: (s) => (s.navs ? filterMenuByBackend(menuConfig, s.navs) : menuConfig),
  },
  actions: {
    /** 取不到（离线 / 老后端）就保持完整静态菜单，不让侧栏变空 */
    load() {
      if (!inflight) {
        inflight = (async () => {
          try {
            const j = await fetchBackendMenu();
            this.navs = (j && (j.navs || j.menu)) || null;
          } catch (_) {
            this.navs = null;
          }
          this.ready = true;
        })();
      }
      return inflight;
    },
    /** 换账号 / 退出后清掉，下次进壳层重新按新账号的岗位取菜单 */
    reset() {
      inflight = null;
      this.navs = null;
      this.ready = false;
    },
  },
});
