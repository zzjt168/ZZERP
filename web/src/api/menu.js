import http from './http';

/** 旧版菜单（按岗位裁剪）：navs[].columns[].items[]，用来对齐新版侧栏的可见项与「+ 新增」权限 */
export const fetchBackendMenu = () => http.get('/api/erp/menu', { silent: true, silentLoading: true, timeout: 4000 });
