import test from 'node:test';
import assert from 'node:assert/strict';
import {
  blankOperator,
  filterOperators,
  formFromRow,
  heldOfMatrix,
  normalizeAccountPerms,
  normalizeBoard,
  normalizeOperatorRow,
  normalizePostMatrix,
  postSaveConfirm,
  rowModuleOn,
  setPerm,
  setRowAll,
  summarizeOperators,
  toOperatorPayload,
  validateOperator,
} from './operator.js';

const board = normalizeBoard({
  ok: true,
  can_manage: true,
  banner: '用户数：3',
  role_options: [{ post: 'owner', label: '老板/CEO' }, { post: 'sales_lead', label: '销售主管' }, { post: '', label: '空' }],
  rows: [
    { account: '19315214308', name: '委外审计', role_post: 'owner', enabled: true, is_ownership: true, can_delete: false, perms: { cost_view: true } },
    { account: '销售1', name: '陈犇', role_post: 'sales_lead', mobile: '13800000000', enabled: false, perms: { cost_view: false, other_creator_docs: 'weird', warehouse_scope: 'specified' } },
    { account: '销售2', name: '李四', erp_posts: ['sales_lead'], join_date: '2026-01-02 10:00' },
    null,
    { name: '无账号' },
  ],
});

test('normalizeBoard：脏数据过滤 / 角色文案 / 停用与所有权', () => {
  assert.equal(board.rows.length, 3);
  assert.deepEqual(board.roleOptions.map((o) => o.value), ['owner', 'sales_lead']);
  assert.equal(board.canManage, true);
  const [own, chen, li] = board.rows;
  assert.equal(own.roleLabel, '老板/CEO');
  assert.equal(own.canDelete, false);
  assert.equal(chen.statusLabel, '停用');
  assert.equal(chen.mobile, '13800000000');
  assert.equal(li.roleCode, 'sales_lead', '没有 role_post 时回落到 erp_posts[0]');
  assert.equal(li.joinDate, '2026-01-02');
  assert.equal(li.enabled, true);
});

test('normalizeAccountPerms：成本 / 售价仅显式 false 才关，枚举脏值回落', () => {
  const p = normalizeAccountPerms({ cost_view: false, other_creator_docs: 'weird', warehouse_scope: 'specified' });
  assert.deepEqual(p, { costView: false, salesPriceView: true, creditEdit: false, otherDocs: 'view', whScope: 'specified' });
  assert.equal(normalizeAccountPerms(null).costView, true);
});

test('filterOperators / summarizeOperators', () => {
  assert.deepEqual(filterOperators(board.rows, { role: 'sales_lead' }).map((r) => r.account), ['销售1', '销售2']);
  assert.deepEqual(filterOperators(board.rows, { status: 'off' }).map((r) => r.account), ['销售1']);
  assert.deepEqual(filterOperators(board.rows, { role: 'sales_lead', status: 'on' }).map((r) => r.account), ['销售2']);
  assert.deepEqual(summarizeOperators(board.rows), { count: 3, enabled: 2 });
});

test('validateOperator：必填 / 账号格式 / 重复账号 / 同名他账号', () => {
  const ok = { ...blankOperator('sales_lead'), account: '销售9', name: '王五' };
  assert.equal(validateOperator(ok, board.rows).ok, true);
  assert.match(validateOperator({ ...ok, account: '' }, board.rows).errors.account, /请填写/);
  assert.match(validateOperator({ ...ok, account: '$$' }, board.rows).errors.account, /格式/);
  assert.match(validateOperator({ ...ok, account: '销售1' }, board.rows).errors.account, /已存在/);
  assert.match(validateOperator({ ...ok, name: '陈犇' }, board.rows).errors.name, /已有账号 销售1/);
  assert.match(validateOperator({ ...ok, roleCode: '' }, board.rows).errors.roleCode, /请选择/);
  // 编辑自己：同名同账号不算重复
  const edit = formFromRow(board.rows[1]);
  assert.equal(validateOperator(edit, board.rows).ok, true);
});

test('toOperatorPayload：字段映射、绑定业务员默认同名、perms 只发 UI 管的项', () => {
  const form = { ...blankOperator('sales_lead'), account: ' 销售  9 ', name: ' 王五 ', mobile: '138', remark: 'x'.repeat(120) };
  form.perms = { costView: false, salesPriceView: true, creditEdit: true, otherDocs: 'edit', whScope: 'none' };
  const p = toOperatorPayload(form);
  assert.equal(p.account, '销售 9');
  assert.equal(p.name, '王五');
  assert.equal(p.role_post, 'sales_lead');
  assert.equal(p.phone, '138');
  assert.equal(p.bind_salesperson, '王五');
  assert.equal(p.default_warehouse, '默认仓');
  assert.equal(p.remark.length, 100);
  assert.deepEqual(p.perms, { cost_view: false, sales_price_view: true, customer_credit_edit: true, other_creator_docs: 'edit', warehouse_scope: 'none' });
});

test('formFromRow → toOperatorPayload：不改动时账号级权限原样回写', () => {
  const row = normalizeOperatorRow({ account: 'a1', name: 'N', role_post: 'finance', perms: { cost_view: false, customer_credit_edit: true, other_creator_docs: 'none', warehouse_scope: 'specified' } });
  const p = toOperatorPayload(formFromRow(row));
  assert.deepEqual(p.perms, { cost_view: false, sales_price_view: true, customer_credit_edit: true, other_creator_docs: 'none', warehouse_scope: 'specified' });
  assert.equal(p.enabled, true);
});

const matrix = normalizePostMatrix({
  post: 'sales_lead',
  label: '销售主管',
  overridden: true,
  can_manage: true,
  groups: [
    {
      group: '销售',
      rows: [
        { name: '销售订单', funcs: [{ perm: 'erp.sales.write', label: '新增', on: true }, { perm: 'erp.sales.view', label: '查看', on: true }, { label: '无权限码', on: true }] },
        { name: '收款', funcs: [{ perm: 'erp.finance.write', label: '新增', on: false }] },
      ],
    },
    { group: '空组', rows: [{ name: '空行', funcs: [] }] },
  ],
});

test('normalizePostMatrix / heldOfMatrix', () => {
  assert.equal(matrix.canManage, true);
  assert.equal(matrix.overridden, true);
  assert.equal(matrix.groups[0].rows[0].funcs.length, 2, '没有权限码的芯片被丢弃');
  assert.deepEqual(heldOfMatrix(matrix.groups), ['erp.sales.write', 'erp.sales.view']);
});

const fresh = () =>
  normalizePostMatrix({
    groups: [
      { group: 'A', rows: [{ name: 'r1', funcs: [{ perm: 'p.view', label: '查看', on: true }, { perm: 'p.write', label: '新增', on: true }] }] },
      { group: 'B', rows: [{ name: 'r2', funcs: [{ perm: 'p.view', label: '查看', on: true }] }, { name: 'r3', funcs: [{ perm: 'q.write', label: '新增', on: false }] }, { name: 'r4', funcs: [] }] },
    ],
  });

test('setPerm：同一权限码出现在多行时联动，否则界面灰了保存后权限仍在', () => {
  const m = fresh();
  setPerm(m.groups, 'p.view', false);
  assert.deepEqual(heldOfMatrix(m.groups), ['p.write']);
  setPerm(m.groups, 'p.view', true);
  assert.deepEqual(heldOfMatrix(m.groups), ['p.view', 'p.write']);
});

test('setRowAll / rowModuleOn：整行亮灭并带动同码芯片', () => {
  const m = fresh();
  const [r1] = m.groups[0].rows;
  const [, r3, r4] = m.groups[1].rows;
  setRowAll(m.groups, r1, false);
  assert.equal(rowModuleOn(r1), false);
  assert.equal(rowModuleOn(m.groups[1].rows[0]), false, 'B 组里同码的「查看」一起灭');
  setRowAll(m.groups, r3, true);
  assert.equal(rowModuleOn(r3), true);
  assert.deepEqual(heldOfMatrix(m.groups), ['q.write']);
  assert.equal(rowModuleOn(r4), false, '没有芯片的行模块始终是关');
});

test('postSaveConfirm 带岗位名与人数', () => {
  assert.match(postSaveConfirm('销售主管', 3), /销售主管.*3 名/);
});
