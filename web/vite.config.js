import { defineConfig, loadEnv } from 'vite';
import vue from '@vitejs/plugin-vue';
import Components from 'unplugin-vue-components/vite';
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers';
import { fileURLToPath, URL } from 'node:url';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const target = env.VITE_API_TARGET || 'http://127.0.0.1:8765';
  const proxied = { target, changeOrigin: true };
  return {
    base: env.VITE_BASE || '/',
    plugins: [
      vue(),
      Components({
        dts: false,
        resolvers: [ElementPlusResolver({ importStyle: 'css' })],
      }),
    ],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: {
      host: '0.0.0.0',
      port: 5173,
      // tokens.css / logo 复用 ../zezong/static，dev 需放行仓库根
      fs: { allow: ['..'] },
      proxy: { '/api': proxied, '/static': proxied },
    },
    build: {
      chunkSizeWarningLimit: 600,
      rollupOptions: {
        output: {
          manualChunks(id) {
            if (!id.includes('node_modules')) return undefined;
            if (/node_modules\/(vue|@vue|vue-router|pinia)\//.test(id)) return 'vendor-vue';
            if (/node_modules\/(axios|follow-redirects|form-data)\//.test(id)) return 'vendor-axios';
            if (/node_modules\/(element-plus|@element-plus|@popperjs|dayjs|lodash-es|@floating-ui|async-validator|memoize-one|normalize-wheel-es)\//.test(id)) return 'vendor-element';
            return 'vendor';
          },
        },
      },
    },
  };
});
