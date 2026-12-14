// 编程中心（OpenChamber Web UI）的嵌入地址。
//
// 默认走同域反代 `/code/`：nginx 把 /code/ 反代到 Mac 上运行的 OpenChamber（:3000），
// 这样 iframe 与 ERP 同源，天然满足 OpenChamber 的 frame-ancestors 'self' 限制，
// 且登录态/cookie 稳定。详见根目录方案书附录。
//
// 也可用构建期变量覆盖，例如指向独立域名或隧道地址：
//   VITE_CODE_CENTER_URL=https://code.example.com/ npm run build
// 若用独立域名，需在 Mac 侧设置 OPENCHAMBER_FRAME_ANCESTORS=https://cn.zzjt.net:8443
export const CODE_CENTER_URL = import.meta.env.VITE_CODE_CENTER_URL || '/code/';

// 是否在页面内显示可手动改写地址的入口（默认开，方便施工期调试；稳定后可关）
export const CODE_CENTER_ALLOW_EDIT = import.meta.env.VITE_CODE_CENTER_ALLOW_EDIT !== '0';

// 本地存储 key：用户在页面里临时改的地址只存本机，不写仓库、不进配置
const LS_KEY = 'zz:code-center-url';

/** 读取当前生效地址：本机覆盖优先，其次构建期配置 */
export function getCodeCenterUrl() {
  try {
    const saved = localStorage.getItem(LS_KEY);
    if (saved) return saved;
  } catch (_) { /* 无痕模式等场景忽略 */ }
  return CODE_CENTER_URL;
}

/** 保存本机覆盖地址；传空串恢复默认 */
export function setCodeCenterUrl(url) {
  try {
    const v = (url || '').trim();
    if (v) localStorage.setItem(LS_KEY, v);
    else localStorage.removeItem(LS_KEY);
  } catch (_) { /* 忽略存储失败 */ }
}
