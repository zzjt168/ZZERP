import http from './http';
import { asArray } from '@/utils/safe';
import { archiveKind, groupBrands, normalizeArchiveRow, normalizeArchiveRows, toArchivePayload } from './adapters/archive';
import { fetchAllProducts } from './products';
import { resetWarehouseCache } from './saleOrders';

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
  if (K.source === 'products-brand') {
    const products = await fetchAllProducts({ q: '' });
    return { rows: normalizeArchiveRows(groupBrands(products), kind), canManage: false };
  }
  const j = unwrap(await http.get(K.listApi, { params: K.listParams }));
  return { rows: normalizeArchiveRows(asArray(j.rows), kind), canManage: !K.readonly && j.can_manage !== false };
}

export async function saveArchive(form, kind) {
  const K = archiveKind(kind);
  const j = unwrap(await http.post(K.saveApi, { ...K.saveExtra, ...toArchivePayload(form, kind) }));
  resetWarehouseCache();
  return normalizeArchiveRow(j.row, kind, 0);
}

export async function deleteArchive(id, kind) {
  const K = archiveKind(kind);
  const j = unwrap(await http.post(K.deleteApi, { ...K.deleteExtra, id }));
  resetWarehouseCache();
  return j;
}
