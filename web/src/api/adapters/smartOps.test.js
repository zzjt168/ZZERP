import test from 'node:test';
import assert from 'node:assert/strict';
import {
  AI_ORDER_TYPES, approvalExtra, blankApprove, blankReport, normalizeAiDraft, normalizeApproval, normalizeOnboarding, normalizeTodoFeed,
  resolveGoto, toAiCreatePayload, toApprovePayload, toReportPayload, validateAiDraft, validateApprove, validateReport,
} from './smartOps.js';

test('normalizeTodoFeed：三段 + 未读数，脏数据不崩', () => {
  const f = normalizeTodoFeed({
    pending_approve: [{ id: 1, kind: 'leave', kind_label: '请假', title: 't', status: 'pending', applicant: '甲', can_decide: true }],
    my_approvals: [{ id: 2, status: 'approved' }],
    notifications: [{ id: 3, title: 'n', read: false, ref_id: '9' }, { id: 4, ref_id: '' }],
    summary: { unread_notifications: 1 },
  });
  assert.equal(f.pending[0].statusLabel, '待批');
  assert.equal(f.pending[0].canDecide, true);
  assert.equal(f.mine[0].statusLabel, '已通过');
  assert.equal(f.msg[0].refId, 9);
  assert.equal(f.msg[1].refId, null);
  assert.equal(f.unread, 1);
  assert.deepEqual(normalizeTodoFeed(null).pending, []);
});

test('approvalExtra：按审批类型展示', () => {
  assert.deepEqual(approvalExtra(normalizeApproval({ kind: 'leave', payload: { start: 'a', end: 'b', reason: 'r' } })), ['起止：a ~ b', '事由：r']);
  assert.match(approvalExtra(normalizeApproval({ kind: 'expense', payload: { category: '差旅', amount: '12', reason: 'r' } }))[0], /金额：¥12/);
  assert.match(approvalExtra(normalizeApproval({ kind: 'seal_use', payload: { company: 'C', file: 'F', reason: 'r' } }))[0], /印章：C/);
});

test('validateApprove / toApprovePayload：三种审批', () => {
  const leave = { ...blankApprove('2026-12-13'), reason: '' };
  assert.equal(validateApprove(leave).errors.reason, '请填写事由');
  assert.equal(validateApprove({ ...leave, reason: 'x', start: '2026-12-14', end: '2026-12-13' }).errors.end, '结束日期不能早于开始日期');
  assert.deepEqual(toApprovePayload({ ...leave, reason: ' 家里有事 ' }), { kind: 'leave', payload: { start: '2026-12-13', end: '2026-12-13', reason: '家里有事' } });
  const exp = { ...blankApprove('d'), kind: 'expense', amount: 0, reason: 'r' };
  assert.equal(validateApprove(exp).errors.amount, '请填写大于 0 的金额');
  assert.deepEqual(toApprovePayload({ ...exp, amount: 12.5 }), { kind: 'expense', payload: { category: '差旅', amount: '12.5', reason: 'r' } });
  const seal = { ...blankApprove('d'), kind: 'seal_use' };
  assert.deepEqual(Object.keys(validateApprove(seal).errors).sort(), ['company', 'file', 'reason']);
  assert.equal(toApprovePayload({ ...seal, company: 'C', file: 'F', reason: 'r' }).payload.company, 'C');
});

test('工作汇报：至少一条；提交时去空行', () => {
  const f = { ...blankReport('2026-12-13') };
  assert.equal(validateReport(f).ok, false);
  const g = { ...f, items: [' 跟进客户 ', '', '出货'], extra: ' 补充 ' };
  assert.equal(validateReport(g).ok, true);
  assert.deepEqual(toReportPayload(g), { date: '2026-12-13', items: ['跟进客户', '出货'], extra: '补充' });
});

test('normalizeOnboarding / resolveGoto', () => {
  const g = normalizeOnboarding({
    title: '新手入门', thesis: 't', iron_rules: ['a'], current_step: 'opening', progress: { done: 13, total: 16, pct: 81 }, counts: { products: 32 },
    steps: [{ id: 'archives', title: '建档案', done_count: 5, task_count: 5, complete: true, tasks: [{ id: 'emp', title: '员工', done: true, auto_done: true, task_key: 'archives.emp', goto: { type: 'menu', id: 'operator' } }] }],
  });
  assert.equal(g.progress.pct, 81);
  assert.equal(g.steps[0].tasks[0].taskKey, 'archives.emp');
  assert.equal(g.currentStep, 'opening');
  assert.equal(normalizeOnboarding(null).currentStep, '');
  assert.deepEqual(resolveGoto({ type: 'menu', id: 'operator' }), { kind: 'menu', id: 'operator' });
  assert.deepEqual(resolveGoto({ type: 'doc', doc_type: 'so' }), { kind: 'menu', id: 'so' });
  assert.deepEqual(resolveGoto({ type: 'module', module: 'advisor' }), { kind: 'menu', id: 'smart_advisor' });
  assert.deepEqual(resolveGoto({ type: 'action', id: 'absorb' }), { kind: 'menu', id: 'absorb_gjp' });
  assert.deepEqual(resolveGoto({ type: 'doc_help' }), { kind: 'help' });
  assert.equal(resolveGoto({ type: 'x' }), null);
  assert.equal(resolveGoto(null), null);
});

test('AI 录单：草稿归一 / 校验 / 合回整份 draft', () => {
  const raw = { doc_type: 'so', partner: '华为', confidence: 0.82, engine: 'rules', warnings: ['w'], lines: [{ product_name: '端子', sku: 'T1', qty: 100, price: 2.5, extra: 'keep' }], intent_reason: 'why', source_text: 's' };
  const d = normalizeAiDraft(raw);
  assert.equal(d.lines[0].qty, 100);
  assert.equal(validateAiDraft(d), '');
  assert.equal(validateAiDraft({ ...d, partner: ' ' }), '请填写往来单位');
  assert.equal(validateAiDraft({ ...d, lines: [] }), '没有可用的商品行');
  assert.equal(validateAiDraft({ ...d, lines: [{ product_name: 'x', sku: '', qty: 0, price: 1 }] }), '每行数量必须大于 0');
  const out = toAiCreatePayload({ ...d, docType: 'outbound', partner: ' 华为 ', lines: [{ product_name: '端子', sku: 'T1', qty: 5, price: 3 }] });
  assert.equal(out.draft.doc_type, 'outbound');
  assert.equal(out.draft.doc_type_label, '销售单（出库）');
  assert.equal(out.draft.partner, '华为');
  assert.equal(out.draft.lines[0].qty, 5);
  assert.equal(out.draft.lines[0].extra, 'keep');
  assert.equal(out.draft.source_text, 's');
  assert.equal(AI_ORDER_TYPES.length, 3);
});
