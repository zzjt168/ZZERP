import http from './http';
import { asArray } from '@/utils/safe';
import { buildParams, defaultDim, normalizeReportRows, reportKind } from './adapters/report';

/** 报表勾选后的批量写操作（配置在 REPORT_KINDS[kind].batch）：POST 一次，返回接口响应 */
export async function runReportBatch(kind, rows, dim = '') {
  const K = reportKind(kind);
  const d = dim || defaultDim(kind);
  const B = K.batchByDim ? K.batchByDim(d) : K.batch;
  if (!B) throw new Error('该报表没有批量操作');
  const j = await http.post(B.api, B.body(rows, d));
  if (!j || j.ok === false) throw new Error((j && j.error) || '操作失败');
  return j;
}

/** 取一份报表：返回 { rows（已 normalize）, data（接口原样，合计栏 / 备注用）} */
export async function fetchReport(kind, { period = '', dim = '' } = {}) {
  const K = reportKind(kind);
  // 接口自己分页的（价格跟踪每页最多 200）：按 page_count 连续取，最多 K.paged.maxPages 页
  const maxPages = K.paged ? K.paged.maxPages : 1;
  let rows = [];
  let j;
  for (let page = 1; page <= maxPages; page++) {
    j = await http.get(K.api, { params: buildParams(kind, { period, dim, page }) });
    if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
    rows = rows.concat(asArray(j.rows));
    if (!K.paged || page >= Number(j.page_count || 1)) break;
  }
  return { rows: normalizeReportRows(K.rowsFrom ? K.rowsFrom(j) : rows, kind, dim), data: j };
}
