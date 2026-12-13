import { defineStore } from 'pinia';
import { fetchUnread } from '@/api/chat';

/** 底栏「沟通」红点：登录后每 30 秒问一次未读数（页面在后台时不问） */
export const useChatStore = defineStore('chat', {
  state: () => ({ report: 0, dm: 0, total: 0 }),
  actions: {
    async refresh() {
      try {
        const j = await fetchUnread();
        if (j && j.ok) {
          this.report = j.report || 0;
          this.dm = j.dm || 0;
          this.total = j.total || 0;
        }
      } catch (_) {
        /* 红点拿不到不影响主流程 */
      }
    },
    clear() {
      this.report = 0;
      this.dm = 0;
      this.total = 0;
    },
  },
});
