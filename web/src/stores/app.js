import { defineStore } from 'pinia';
import http from '@/api/http';

export const useAppStore = defineStore('app', {
  state: () => ({ health: null }),
  actions: {
    async checkHealth() {
      this.health = await http.get('/api/health');
    },
  },
});
