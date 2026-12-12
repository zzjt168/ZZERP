import http from './http';
import { asArray } from '@/utils/safe';
import { categoryKind, normalizeCategoryRow, normalizeCategoryRows, toCategoryPayload } from './adapters/partnerCategory';

function unwrap(j) {
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return j;
}

/** 分类全量（后端按树形 DFS 展开，带 depth） */
export async function fetchCategories(kind) {
  const K = categoryKind(kind);
  const j = unwrap(await http.get(K.api ? K.api.list : '/api/erp/partner-categories', { params: K.api ? {} : { kind: K.kind } }));
  return normalizeCategoryRows(asArray(j.rows), kind);
}

/** 新增（含下级：form.parentId 有值）/ 改名 / 改上级 */
export async function saveCategory(form, kind) {
  const K = categoryKind(kind);
  const j = unwrap(await http.post(K.api ? K.api.save : '/api/erp/partner-categories', toCategoryPayload(form, kind)));
  return normalizeCategoryRow(j.row, kind);
}

export async function deleteCategory(id, kind) {
  const K = categoryKind(kind);
  return unwrap(await http.post(K.api ? K.api.delete : '/api/erp/partner-categories/delete', K.api ? { id: Number(id) } : { kind: K.kind, id }));
}

/** direction: up | down（同级内上移 / 下移） */
export async function moveCategory(id, direction, kind) {
  const K = categoryKind(kind);
  return unwrap(await http.post(K.api ? K.api.move : '/api/erp/partner-categories/move', K.api ? { id: Number(id), direction } : { kind: K.kind, id, direction }));
}
