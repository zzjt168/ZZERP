import http from './http';
import {
  normalizeBackup,
  normalizeBackupList,
  normalizeClosing,
  normalizeClosingResult,
  normalizeCostRecalc,
  normalizeInitPreview,
  normalizeInitResult,
  normalizeInitStatus,
  normalizeOverview,
  normalizeRestorePreview,
  normalizeCurrent,
} from './adapters/systemTools';

function unwrap(j) {
  if (!j || j.ok === false) {
    const e = new Error((j && j.error) || '请求失败');
    e.need = j && j.need;
    throw e;
  }
  return j;
}

// ── 成本重算 ──
export async function previewCostRecalc() {
  return normalizeCostRecalc(unwrap(await http.get('/api/erp/stock/cost-recalc', { params: { dry: 1 } })));
}

/** backup:true → 后端先打「成本重算前」备份点，打不成功就不重算 */
export async function runCostRecalc({ backup = true } = {}) {
  return normalizeCostRecalc(unwrap(await http.post('/api/erp/stock/cost-recalc', { dry_run: false, backup })));
}

// ── 结存 ──
export async function fetchClosing() {
  return normalizeClosing(unwrap(await http.get('/api/erp/stock/closing')));
}

export async function createClosing() {
  return normalizeClosingResult(unwrap(await http.post('/api/erp/stock/closing', {})));
}

// ── 备份 / 还原（仅老板） ──
export async function fetchBackups() {
  return normalizeBackupList(unwrap(await http.get('/api/erp/system/backups')));
}

export async function createBackup(label = '') {
  return normalizeBackup(unwrap(await http.post('/api/erp/system/backups', { label })).backup);
}

export async function fetchRestorePreview(id) {
  return normalizeRestorePreview(unwrap(await http.get('/api/erp/system/backups/restore-preview', { params: { id } })));
}

export async function restoreBackup(id, { confirm, ack }) {
  const j = unwrap(await http.post('/api/erp/system/backups/restore', { id, confirm, ack }));
  return { restored: normalizeBackup(j.restored), preBackup: normalizeBackup(j.pre_backup), current: normalizeCurrent(j.current) };
}

// ── 系统初始化（仅老板） ──
export async function fetchInitStatus() {
  return normalizeInitStatus(unwrap(await http.get('/api/erp/system/init-status')));
}

export async function fetchInitPreview(mode) {
  return normalizeInitPreview(unwrap(await http.get('/api/erp/system/init-preview', { params: { mode } })));
}

export async function runInit({ mode, confirm, dbName, ackBusiness, ackArchives }) {
  return normalizeInitResult(
    unwrap(await http.post('/api/erp/system/init', { mode, confirm, db_name: dbName, ack_business: !!ackBusiness, ack_archives: !!ackArchives })),
  );
}

// ── 概况 ──
export async function fetchOverview(period = 'month') {
  return normalizeOverview(unwrap(await http.get('/api/erp/overview', { params: { period } })));
}
