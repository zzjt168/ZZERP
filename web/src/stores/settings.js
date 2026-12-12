import { defineStore } from 'pinia';
import { DEFAULT_LEVEL, applyLevel, loadLevel, saveLevel } from '@/utils/fontScale';

/** 界面偏好（存本机 localStorage）：目前只有字体大小 */
export const useSettingsStore = defineStore('settings', {
  state: () => ({ fontLevel: DEFAULT_LEVEL }),
  actions: {
    /** 启动时调用：读取已存档位并立刻写入 :root，避免首屏闪一下标准字号 */
    init() {
      this.fontLevel = applyLevel(document.documentElement, loadLevel(localStorage));
    },
    setFontLevel(level) {
      this.fontLevel = applyLevel(document.documentElement, level);
      saveLevel(localStorage, this.fontLevel);
    },
  },
});
