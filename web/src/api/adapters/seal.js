// 合同盖章 new：纯函数适配层（无依赖，可 node --test）。
// 接口（seal_mobile_server，手机 App 同一套）：GET /api/seals、POST /api/doc-preview、POST /api/stamp、GET /api/recent、
// POST /api/stamp-delete、POST /api/mark-matte + /api/mark-save（我的印章 / 签名）。只写泽众本地的盖章输出目录和章库，不碰管家婆。
import { asArray, asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

export const SEAL_PAGE = { menuId: 'contract_seal_new', path: '/sales/seal', routeName: 'SealStamp', title: '合同盖章new' };
export const SEAL_MAX_MB = 40;
export const MARK_MAX_MB = 20;
export const DEFAULT_SCALE = 0.18;
export const MIN_SCALE = 0.08;
export const MAX_SCALE = 0.55;

export function normalizeSeal(raw) {
  const s = asObj(raw);
  return { id: str(s.id), short: str(s.short || s.name), name: str(s.name), kind: str(s.kind) || '公章', source: str(s.source) || 'company', markKind: str(s.mark_kind) || 'seal' };
}

export function normalizeSeals(raw) {
  const j = asObj(raw);
  return { company: objList(j.company).map(normalizeSeal), mine: objList(j.mine).map(normalizeSeal) };
}

export const normalizeRecent = (raw) => objList(asObj(raw).files).map((f) => ({ name: str(f.name), mtime: str(f.mtime), downloadUrl: str(f.download_url), viewUrl: str(f.view_url) }));

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

let pid = 0;
/** 新预放：落在页面右下角附近，叠放时每枚错开一点避免完全重合 */
export function newPlacement(sealId, existing = []) {
  pid += 1;
  const n = asArray(existing).length;
  return { id: `p${pid}`, sealId, relX: clamp(0.78 - 0.07 * (n % 4), 0.05, 0.95), relY: clamp(0.82 - 0.05 * (n % 4), 0.05, 0.95), scale: DEFAULT_SCALE };
}

export const clampScale = (v) => clamp(num(v) || DEFAULT_SCALE, MIN_SCALE, MAX_SCALE);

/** 拖动：像素位移 → 相对位置（按预览图宽高归一化，中心点限制在页内） */
export function movePlacement(p, dxPx, dyPx, width, height) {
  if (!(width > 0) || !(height > 0)) return p;
  return { ...p, relX: clamp(p.relX + dxPx / width, 0, 1), relY: clamp(p.relY + dyPx / height, 0, 1) };
}

export function validateStamp({ file, placements }) {
  if (!file) return '请先导入合同（PDF 或图片）';
  if (!asArray(placements).length) return '请先点章预放到合同上';
  if (file.size > SEAL_MAX_MB * 1024 * 1024) return `文件太大（限 ${SEAL_MAX_MB}MB）`;
  const ext = str(file.name).toLowerCase().split('.').pop();
  if (!['pdf', 'png', 'jpg', 'jpeg', 'webp', 'bmp', 'heic'].includes(ext)) return '只支持 PDF / 图片';
  return '';
}

export function toStampPayload({ filename, dataB64, placements, pages = 'last' }) {
  const list = asArray(placements);
  return {
    seal_id: list[0] ? list[0].sealId : '',
    filename,
    data_b64: dataB64,
    pages,
    placements: list.map((p) => ({ id: p.id, seal_id: p.sealId, rel_x: p.relX, rel_y: p.relY, scale: p.scale, rotate_deg: -10 })),
  };
}

export const markKindLabel = (k) => (k === 'signature' ? '签名' : '印章');
