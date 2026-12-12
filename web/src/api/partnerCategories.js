import http from './http';
import { asArray } from '@/utils/safe';
import { categoryKind, normalizeCategoryRow, normalizeCategoryRows, toCategoryPayload } from './adapters/partnerCategory';

function unwrap(j) {
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return j;
}

/** 分类全量（后端按树形 DFS 展开，带 depth） */
export async function fetchCategories(kind) {
  const j = unwrap(await http.get('/api/erp/partner-categories', { params: { kind: categoryKind(kind).kind } }));
  return normalizeCategoryRows(asArray(j.rows));
}

/** 新增（含下级：form.parentId 有值）/ 改名 / 改上级 */
export async function saveCategory(form, kind) {
  const j = unwrap(await http.post('/api/erp/partner-categories', toCategoryPayload(form, kind)));
  return normalizeCategoryRow(j.row);
}

export async function deleteCategory(id, kind) {
  return unwrap(await http.post('/api/erp/partner-categories/delete', { kind: categoryKind(kind).kind, id }));
}

/** direction: up | down（同级内上移 / 下移） */
export async function moveCategory(id, direction, kind) {
  return unwrap(await http.post('/api/erp/partner-categories/move', { kind: categoryKind(kind).kind, id, direction }));
}
