import http from './http';
import { asArray } from '@/utils/safe';
import { archiveKind, normalizeArchiveRow, normalizeArchiveRows, toArchivePayload } from './adapters/archive';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.need = j && j.need;
    throw e;
  }
  return j;
}

/** 档案全量（后端无分页）；业务员接口返回 rows，其余档案同样返回 rows */
export async function fetchArchives(kind) {
  const K = archiveKind(kind);
  const j = unwrap(await http.get(K.listApi));
  return { rows: normalizeArchiveRows(asArray(j.rows), kind), canManage: j.can_manage !== false };
}

export async function saveArchive(form, kind) {
  const K = archiveKind(kind);
  const j = unwrap(await http.post(K.saveApi, toArchivePayload(form, kind)));
  return normalizeArchiveRow(j.row, kind);
}

export async function deleteArchive(id, kind) {
  const K = archiveKind(kind);
  return unwrap(await http.post(K.deleteApi, { id }));
}
