import { createApp } from 'vue';
import { createPinia } from 'pinia';
import App from './App.vue';
import router from './router';
import { setUnauthorizedHandler } from './api/http';
import { useAuthStore } from './stores/auth';
import { useTabsStore } from './stores/tabs';
import './styles/theme.css';
import './styles/layout.css';

const app = createApp(App);
app.use(createPinia()).use(router);

setUnauthorizedHandler(() => {
  useAuthStore().clear();
  useTabsStore().reset();
  const cur = router.currentRoute.value;
  if (cur.name !== 'Login') router.replace({ name: 'Login', query: { redirect: cur.fullPath } });
});

app.mount('#app');
