import http from './http';
import { normalizeReturnRate, toReturnRatePayload } from './adapters/returnRate';

function unwrap(j) {
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return j;
}

export async function fetchReturnRate() {
  return normalizeReturnRate(unwrap(await http.get('/api/erp/settings/return_rate')));
}

export async function saveReturnRate(form) {
  return normalizeReturnRate(unwrap(await http.post('/api/erp/settings/return_rate', toReturnRatePayload(form))));
}
