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
      proxy: {
        '/api': proxied,
        '/static': proxied,
        // ZZCoder 编程中心后端（web/src/server，默认 8770）：只去前缀，客户端自己带 /api
        '/zzcoder-api': {
          target: env.VITE_ZZCODER_TARGET || 'http://127.0.0.1:8770',
          changeOrigin: true,
          ws: true,
          rewrite: (p) => p.replace(/^\/zzcoder-api/, ''),
        },
      },
    },
    build: {
      chunkSizeWarningLimit: 600,
      rollupOptions: {
        output: {
          // includeDependenciesRecursively:false 是关键：默认 true 时 el-table / 日期选择 / 树的分组会把 input、popper、scrollbar 等
          // 公共依赖一并卷进去，入口就被迫下载整包（登录页多下 ~60KB 压缩 JS）。表格 / 日期 / 树只在用到它们的页面才下载。
          advancedChunks: {
            includeDependenciesRecursively: false,
            groups: [
              { name: 'vendor-vue', test: /node_modules\/(vue|@vue|vue-router|pinia)\//, priority: 50 },
              { name: 'vendor-axios', test: /node_modules\/(axios|follow-redirects|form-data)\//, priority: 50 },
              { name: 'vendor-el-table', test: /node_modules\/element-plus\/es\/components\/(table|table-column|table-v2)\//, priority: 40 },
              { name: 'vendor-el-date', test: /node_modules\/(element-plus\/es\/components\/(date-picker|date-picker-panel|time-picker|time-select)\/|dayjs\/)/, priority: 40 },
              { name: 'vendor-el-tree', test: /node_modules\/element-plus\/es\/components\/(tree|tree-select)\//, priority: 40 },
              { name: 'vendor-element', test: /node_modules\/(element-plus|@element-plus|@popperjs|lodash-es|@floating-ui|async-validator|memoize-one|normalize-wheel-es)\//, priority: 30 },
              { name: 'vendor', test: /node_modules\//, priority: 10 },
            ],
          },
        },
      },
    },
  };
});
