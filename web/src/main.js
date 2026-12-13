import { createApp } from 'vue';
import { createPinia } from 'pinia';
import App from './App.vue';
import router from './router';
import { setUnauthorizedHandler } from './api/http';
import { useAuthStore } from './stores/auth';
import { useTabsStore } from './stores/tabs';
import { useMenuStore } from './stores/menu';
import { useSettingsStore } from './stores/settings';
import { initInstallPrompt } from './utils/a2hs';
// ElMessage / ElMessageBox 是命令式调用，unplugin 的按需样式不会替它们引样式，需手动引
import 'element-plus/es/components/message/style/css';
import 'element-plus/es/components/message-box/style/css';
import './styles/theme.css';
import './styles/layout.css';
import './styles/mobile.css';

const app = createApp(App);
app.use(createPinia()).use(router);
useSettingsStore().init();
initInstallPrompt();

setUnauthorizedHandler(() => {
  useAuthStore().clear();
  useTabsStore().reset();
  useMenuStore().reset();
  const cur = router.currentRoute.value;
  if (cur.name !== 'Login') router.replace({ name: 'Login', query: { redirect: cur.fullPath } });
});

app.mount('#app');
