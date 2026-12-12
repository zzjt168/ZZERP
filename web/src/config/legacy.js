// 旧版网页端入口（zezong/static/gjp_web.*，后端 `/`）。新版挂在 /web/ 下，旧版在站点根。
// 本机 dev（vite :5173）里 `/` 是新版自己，要跳旧版需在 .env 里设 VITE_LEGACY_URL=http://127.0.0.1:8765/
export const LEGACY_URL = import.meta.env.VITE_LEGACY_URL || '/';
