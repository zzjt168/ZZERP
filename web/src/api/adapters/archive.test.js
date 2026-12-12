import test from 'node:test';
import assert from 'node:assert/strict';
import {
  ARCHIVE_KINDS,
  archiveKind,
  archiveSnapshot,
  blankArchive,
  filterArchives,
  findSameArchiveName,
  normalizeArchiveRow,
  normalizeArchiveRows,
  summarizeArchives,
  toArchivePayload,
  validateArchive,
} from './archive.js';

// 夹具字段取自 ArchiveStore / salespeople 的真实输出
const wh = normalizeArchiveRows(
  [
    { id: 'wh001', code: '01', name: '默认仓', mnemonic: 'MRC', contact: '', phone: '', address: '', note: '', status: '启用', sort: 1 },
    { id: 'wh002', code: 'QS01', name: '东莞企石', mnemonic: 'DGQS', contact: '秦主管', phone: '13800000000', status: '启用' },
    { id: 'wh006', code: 'SD01', name: '山东货良品仓', status: '停用', note: '我们不对账' },
    null,
  ],
  'warehouse',
);

test('ARCHIVE_KINDS：六种档案，路径 / 路由名 / 菜单 id 不重复，每个都有必填的名称字段', () => {
  const kinds = Object.values(ARCHIVE_KINDS);
  assert.equal(kinds.length, 6);
  for (const k of ['listPath', 'routeName', 'menuId', 'tableKey']) assert.equal(new Set(kinds.map((x) => x[k])).size, 6, k);
  for (const K of kinds) assert.ok(K.fields.find((f) => f.prop === 'name' && f.required), `${K.key} 缺必填名称`);
  assert.equal(ARCHIVE_KINDS.salesperson.listApi, '/api/erp/salespeople');
  assert.equal(ARCHIVE_KINDS.salesperson.writePerm, 'erp.operators');
  assert.equal(ARCHIVE_KINDS.warehouse.deleteApi, '/api/erp/archives/warehouse/delete');
  assert.equal(archiveKind('nope').key, 'warehouse');
});

test('normalizeArchiveRow：取配置里的字段，缺省补启用，脏数据兜底，money 转数字', () => {
  assert.equal(wh.length, 3);
  assert.equal(wh[0].name, '默认仓');
  assert.equal(wh[2].status, '停用');
  assert.equal(wh[2].disabled, true);
  const st = normalizeArchiveRow({ id: 'st001', name: '现金', opening: '12.5', balance: null }, 'settle');
  assert.equal(st.opening, 12.5);
  assert.equal(st.balance, 0);
  assert.equal(st.status, '启用');
  assert.equal(normalizeArchiveRow(null, 'warehouse').id, '');
  assert.equal(normalizeArchiveRow({ id: 5, name: 'x', depth: '1' }, 'expense').depth, 1);
});

test('filterArchives：关键字覆盖 编号 / 名称 / 助记码 / 联系人 / 电话，状态单选', () => {
  assert.deepEqual(filterArchives(wh, 'warehouse', { q: 'dgqs' }).map((r) => r.id), ['wh002']);
  assert.deepEqual(filterArchives(wh, 'warehouse', { q: '秦主管 1380' }).map((r) => r.id), ['wh002']);
  assert.deepEqual(filterArchives(wh, 'warehouse', { status: '停用' }).map((r) => r.id), ['wh006']);
  assert.equal(filterArchives(wh, 'warehouse', {}).length, 3);
});

test('summarizeArchives：结算账户合计期初 / 余额，其他档案只有条数', () => {
  const rows = [
    normalizeArchiveRow({ id: 'a', name: '现金', opening: 100.1, balance: 50 }, 'settle'),
    normalizeArchiveRow({ id: 'b', name: '银行', opening: 200.2, balance: 25.5 }, 'settle'),
  ];
  assert.deepEqual(summarizeArchives(rows, 'settle'), { count: 2, opening: 300.3, balance: 75.5 });
  assert.deepEqual(summarizeArchives(wh, 'warehouse'), { count: 3 });
});

test('blankArchive / findSameArchiveName', () => {
  assert.deepEqual(blankArchive('settle'), { id: '', code: '', name: '', mnemonic: '', opening: 0, balance: 0, status: '启用' });
  assert.equal(blankArchive('expense').direction, '借方');
  assert.equal(blankArchive('income').direction, '贷方');
  assert.equal(findSameArchiveName(wh, ' 默认仓 ').id, 'wh001');
  assert.equal(findSameArchiveName(wh, '默认仓', 'wh001'), null);
  assert.equal(findSameArchiveName(wh, ''), null);
});

test('validateArchive：名称必填 / 同名拦截 / 电话邮箱格式', () => {
  const f = blankArchive('warehouse');
  assert.equal(validateArchive(f, 'warehouse', wh).errors.name, '请填写仓库名称');
  assert.match(validateArchive({ ...f, name: '默认仓' }, 'warehouse', wh).errors.name, /已有同名仓库「默认仓」/);
  assert.equal(validateArchive({ ...f, name: '新仓', phone: '0755-8888 1234' }, 'warehouse', wh).ok, true);
  assert.equal(validateArchive({ ...f, name: '新仓', phone: 'abc' }, 'warehouse', wh).errors.phone, '电话只能含数字、+ - ( ) 空格');
  const sp = blankArchive('salesperson');
  assert.equal(validateArchive({ ...sp, name: '李四', email: 'x@' }, 'salesperson', []).errors.email, '邮箱格式不对');
  assert.equal(validateArchive({ ...sp, name: '李四', email: 'a@b.cn' }, 'salesperson', []).ok, true);
  assert.equal(validateArchive({ ...wh[0] }, 'warehouse', wh).ok, true, '编辑自己不算同名');
});

test('toArchivePayload：只发表单项，去首尾空格；只读列（当前余额）不发；有 id 带 id', () => {
  const p = toArchivePayload({ id: '', code: ' 02 ', name: ' 招行 ', mnemonic: '', opening: '100', balance: 999, status: '启用' }, 'settle');
  assert.deepEqual(p, { code: '02', name: '招行', mnemonic: '', opening: 100, status: '启用' });
  assert.equal('balance' in p, false);
  assert.equal(toArchivePayload({ id: 'wh001', name: 'x' }, 'warehouse').id, 'wh001');
  assert.equal(archiveSnapshot({ name: 'a' }, 'warehouse'), archiveSnapshot({ name: 'a' }, 'warehouse'));
  assert.notEqual(archiveSnapshot({ name: 'a' }, 'warehouse'), archiveSnapshot({ name: 'b' }, 'warehouse'));
});
