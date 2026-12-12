import http from './http';
import { asArray } from '@/utils/safe';
import { buildParams, normalizeReportRows, reportKind } from './adapters/report';

/** 取一份报表：返回 { rows（已 normalize）, data（接口原样，合计栏 / 备注用）} */
export async function fetchReport(kind, { period = '', dim = '' } = {}) {
  const K = reportKind(kind);
  const j = await http.get(K.api, { params: buildParams(kind, { period, dim }) });
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return { rows: normalizeReportRows(asArray(j.rows), kind, dim), data: j };
}
