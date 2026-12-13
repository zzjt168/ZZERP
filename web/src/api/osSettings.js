import http from './http';
import { asObj } from '../utils/safe';

function unwrap(j) {
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return j;
}

export async function fetchOsSettings() {
  return asObj(unwrap(await http.get('/api/erp/settings/os')).settings);
}

/** 只发补丁树；后端按路径合并，返回合并后的整棵树 */
export async function saveOsSettings(patch) {
  return asObj(unwrap(await http.post('/api/erp/settings/os', { settings: patch })).settings);
}
