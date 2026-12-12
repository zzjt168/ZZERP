import test from 'node:test';
import assert from 'node:assert/strict';
import {
  ARCHIVE_KINDS,
  archiveKind,
  archiveSnapshot,
  blankArchive,
  filterArchives,
  findSameArchiveName,
  groupBrands,
  normalizeArchiveRow,
  normalizeArchiveRows,
  summarizeArchives,
  toArchivePayload,
  validateArchive,
  visibleFields,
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

test('ARCHIVE_KINDS：四十种档案，路径 / 路由名 / 菜单 id 不重复；可编辑的都有必填名称，只读的不能有写入口', () => {
  const kinds = Object.values(ARCHIVE_KINDS);
  assert.equal(kinds.length, 40);
  for (const k of ['listPath', 'routeName', 'menuId', 'tableKey']) assert.equal(new Set(kinds.map((x) => x[k])).size, 40, k);
  for (const K of kinds) {
    // 通用扩展档案（quick）的主键字段不一定叫 name（条码 / 字段名 / 签名），其余档案必须有必填 name
    const isAddon = K.listApi === '/api/erp/addon';
    if (!isAddon) assert.ok(K.fields.find((f) => f.prop === 'name'), `${K.key} 缺名称字段`);
    if (!K.readonly) assert.ok(K.fields.find((f) => f.required), `${K.key} 缺必填项`);
    if (!K.readonly && !isAddon) assert.ok(K.fields.find((f) => f.prop === 'name' && f.required), `${K.key} 缺必填名称`);
    assert.ok(K.fields.find((f) => f.card === 'title') || K.readonly, `${K.key} 没有卡片标题列`);
  }
  assert.deepEqual(kinds.filter((k) => k.readonly).map((k) => k.key).sort(), ['brand', 'goods_nature', 'goods_spec', 'price_level', 'rfid', 'sms_detail', 'sms_vol', 'svc_buy', 'svc_mall']);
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

test('商品侧档案：商品单位 / 价格类型走 /api/erp/addon（带 kind），品牌 / 价格等级走 biz-report 且只读', () => {
  const u = archiveKind('goods_unit');
  assert.equal(u.listApi, '/api/erp/addon');
  assert.deepEqual(u.listParams, { kind: 'goods_unit' });
  assert.deepEqual(u.saveExtra, { kind: 'goods_unit' });
  assert.deepEqual(u.deleteExtra, { kind: 'goods_unit', action: 'delete' });
  assert.equal(u.menuId, 'goods_unit');
  assert.equal(archiveKind('price_type').readonly, false);
  const b = archiveKind('brand');
  assert.equal(b.listApi, '/api/erp/biz-report');
  assert.deepEqual(b.listParams, { kind: 'brand', limit: 500 });
  assert.equal(b.readonly, true);
  assert.equal(archiveKind('warehouse').readonly, false);
  assert.equal(archiveKind('warehouse').listParams, undefined);
});

test('汇总报表行没有 id：品牌用序号、价格等级用货号做行键；from 取别名字段；int / money 转数字', () => {
  const brands = normalizeArchiveRows([{ brand: '未填品牌', cnt: 12 }, { brand: '品牌甲', cnt: '3' }], 'brand');
  assert.deepEqual(brands.map((r) => [r.id, r.name, r.cnt]), [['row0', '未填品牌', 12], ['row1', '品牌甲', 3]]);
  const pl = normalizeArchiveRows([{ sku: 'T-1', name: '端子', cost: 0.3, price: '0.5', trade_price: 0.4 }], 'price_level');
  assert.deepEqual(pl[0], { id: 'T-1', depth: 0, disabled: false, locked: false, sku: 'T-1', name: '端子', cost: 0.3, price: 0.5, trade_price: 0.4 });
  assert.deepEqual(summarizeArchives(pl, 'price_level'), { count: 1 });
  assert.deepEqual(filterArchives(brands, 'brand', { q: '品牌甲' }).map((r) => r.id), ['row1']);
  assert.equal(filterArchives(brands, 'brand', { q: '12' }).length, 0, 'int 列不参与关键字匹配');
});

test('visibleFields：没有成本查看权限时去掉价格等级的「成本」列', () => {
  assert.deepEqual(visibleFields('price_level', true).map((f) => f.prop), ['sku', 'name', 'cost', 'price', 'trade_price']);
  assert.deepEqual(visibleFields('price_level', false).map((f) => f.prop), ['sku', 'name', 'price', 'trade_price']);
  assert.equal(visibleFields('warehouse', false).length, archiveKind('warehouse').fields.length);
});

test('groupBrands：品牌空用供应商，都空算「未填品牌」，按商品数降序', () => {
  const rows = groupBrands([
    { brand: '甲牌' }, { brand: '甲牌' }, { brand: ' ', supplier: '东莞厂' }, { brand: '', supplier: '' }, { brand: '乙牌' }, { brand: '乙牌' }, { brand: '乙牌' }, null,
  ]);
  assert.deepEqual(rows, [{ brand: '乙牌', cnt: 3 }, { brand: '甲牌', cnt: 2 }, { brand: '东莞厂', cnt: 1 }, { brand: '未填品牌', cnt: 2 }].sort((a, b) => b.cnt - a.cnt || a.brand.localeCompare(b.brand, 'zh-CN')));
  assert.deepEqual(groupBrands([]), []);
  assert.equal(archiveKind('brand').source, 'products-brand');
});

test('第十批：剩余扩展档案配置（单例 / 创建后只读 / 只读展示 / 带「+」的才有 quick）', () => {
  const A = ARCHIVE_KINDS;
  assert.equal(A.sms_set.noAdd, true);
  assert.equal(A.sms_set.noDelete, true);
  assert.equal(A.sms_mass.createOnly, true);
  assert.ok(A.sms_mass.fields.find((x) => x.prop === 'phones' && x.required));
  assert.equal(A.sms_mass.fields.find((x) => x.prop === 'created_at').form, false);
  for (const k of ['sms_detail', 'sms_vol', 'svc_buy', 'svc_mall', 'rfid']) assert.equal(A[k].readonly, true, k);
  for (const k of ['ws_list', 'ws_map', 'ws_order', 'ws_after', 'ws_out', 'ws_in', 'sms_push', 'sms_mass', 's_migrate']) assert.equal(A[k].quick, true, `${k} 旧版带「+」`);
  for (const k of ['sms_set', 'sms_pkg', 'barcode_map', 'barcode_plan', 'r_paytong']) assert.equal(A[k].quick, false, `${k} 旧版没有「+」`);
  // 设备管理「类型」字段改名 device_kind（原名 kind 与接口路由键重名，保存会冲掉路由键）
  assert.ok(A.s_device.fields.find((x) => x.prop === 'device_kind' && x.form !== false));
  assert.equal(A.s_device.fields.find((x) => x.prop === 'kind'), undefined);
  const payload = toArchivePayload({ id: 'x1', phones: '13800000000, 13900000000', sign: '润邦', content: '你好', status: '已记账', created_at: '2026', note: '' }, 'sms_mass');
  assert.deepEqual(Object.keys(payload).sort(), ['content', 'id', 'note', 'phones', 'sign']);
  // 同名拦截只对按名称唯一的页
  assert.equal(validateArchive({ id: '', name: '甲', rate: '' }, 'ws_map', [{ id: '1', name: '甲' }]).ok, false, 'ws_map 缺必填「网店货号」');
  assert.equal(validateArchive({ id: '', remote_sku: 'R1', name: '甲' }, 'ws_map', [{ id: '1', name: '甲' }]).ok, true, '品名重复不拦');
  assert.equal(validateArchive({ id: '', name: '本机浏览器' }, 's_device', [{ id: '1', name: '本机浏览器' }]).ok, false, '设备名重复被拦');
});

test('第十批：网店单据类的「状态」是自由文本，新增时不默认「启用」', () => {
  assert.equal(blankArchive('ws_order').status, '');
  assert.equal(blankArchive('ws_list').status, '启用');
  assert.equal(normalizeArchiveRow({ id: 'x', order_no: 'W1' }, 'ws_order', 0).status, '');
  assert.equal(normalizeArchiveRow({ id: 'x', name: '店' }, 'ws_list', 0).status, '启用');
});

test('第十一批：会计科目树 / 条码管理商品行锁定 / select 显示中文', () => {
  const A = ARCHIVE_KINDS.acct;
  assert.equal(A.listPath, '/archives/acct');
  assert.equal(A.menuId, 'a_acct');
  assert.equal(A.tree, true);
  assert.equal(A.listApi, '/api/erp/archives/acct');
  assert.deepEqual(A.fields.find((x) => x.prop === 'category').options.map((o) => o.value), ['asset', 'liability', 'equity', 'income', 'expense']);
  assert.equal(ARCHIVE_KINDS.barcode_mgr.readonly, false);
  const rows = normalizeArchiveRows([{ id: 'p3', barcode: '690', sku: 'A', from_product: true }, { id: 'abc', barcode: 'M-1' }], 'barcode_mgr');
  assert.deepEqual(rows.map((r) => r.locked), [true, false]);
  assert.equal(normalizeArchiveRow({ id: 'x', device_kind: '安卓', name: '平板' }, 's_device', 0).device_kind, '安卓');
});
