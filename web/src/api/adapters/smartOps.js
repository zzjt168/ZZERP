// AI 智管里「可操作」的页：我的待办（审批 / 消息）、工作汇报、新手入门、AI 助手录单的纯函数适配层（无依赖，可 node --test）。
// 接口：/api/todo/{feed,read}、/api/approve/{id,decide,create}、/api/report/{mine,submit}、
// /api/erp/onboarding(+/mark)、/api/erp/ai-order/{examples,parse,create}。这些接口都只写泽众自己的库，不碰管家婆。
import { asArray, asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

/* ───────── 我的待办 ───────── */

export const TODO_SEGS = [
  { id: 'pending', label: '待我批', empty: '没有待你审批的单据' },
  { id: 'mine', label: '我发起的', empty: '你还没发起过审批' },
  { id: 'msg', label: '消息', empty: '暂无消息' },
];

export const APPROVE_STATUS = { pending: '待批', approved: '已通过', rejected: '已驳回', done: '完成' };

export function normalizeApproval(raw) {
  const a = asObj(raw);
  return {
    id: a.id == null ? null : a.id,
    kind: str(a.kind),
    kindLabel: str(a.kind_label),
    title: str(a.title),
    status: str(a.status),
    statusLabel: APPROVE_STATUS[str(a.status)] || str(a.status),
    applicant: str(a.applicant),
    createdAt: str(a.created_at),
    payload: asObj(a.payload),
    canDecide: !!a.can_decide,
  };
}

export function normalizeNotification(raw) {
  const n = asObj(raw);
  return { id: n.id == null ? null : n.id, title: str(n.title), body: str(n.body), createdAt: str(n.created_at), read: !!n.read, refId: n.ref_id == null || n.ref_id === '' ? null : Number(n.ref_id) };
}

export function normalizeTodoFeed(raw) {
  const j = asObj(raw);
  return {
    pending: objList(j.pending_approve).map(normalizeApproval),
    mine: objList(j.my_approvals).map(normalizeApproval),
    msg: objList(j.notifications).map(normalizeNotification),
    unread: num(asObj(j.summary).unread_notifications),
  };
}

/** 审批详情里按类型展示的说明行 */
export function approvalExtra(a) {
  const p = asObj(a.payload);
  if (a.kind === 'leave') return [`起止：${str(p.start)} ~ ${str(p.end)}`, `事由：${str(p.reason)}`];
  if (a.kind === 'expense') return [`类别：${str(p.category)} · 金额：¥${str(p.amount)}`, `说明：${str(p.reason)}`];
  return [`印章：${str(p.company)}`, `文件：${str(p.file)}`, `事由：${str(p.reason)}`];
}

export const APPROVE_KINDS = [
  { value: 'leave', label: '请假' },
  { value: 'expense', label: '报销' },
  { value: 'seal_use', label: '用章申请' },
];

export const blankApprove = (today) => ({ kind: 'leave', start: today, end: today, reason: '', category: '差旅', amount: null, company: '', file: '' });

export function validateApprove(form) {
  const errors = {};
  if (form.kind === 'leave') {
    if (!form.start || !form.end) errors.start = '请选择起止日期';
    else if (form.end < form.start) errors.end = '结束日期不能早于开始日期';
    if (!str(form.reason).trim()) errors.reason = '请填写事由';
  } else if (form.kind === 'expense') {
    if (!str(form.category).trim()) errors.category = '请填写类别';
    if (!(Number(form.amount) > 0)) errors.amount = '请填写大于 0 的金额';
    if (!str(form.reason).trim()) errors.reason = '请填写说明';
  } else {
    if (!str(form.company).trim()) errors.company = '请填写用章公司 / 章名';
    if (!str(form.file).trim()) errors.file = '请填写文件说明';
    if (!str(form.reason).trim()) errors.reason = '请填写事由';
  }
  return { ok: Object.keys(errors).length === 0, errors };
}

export function toApprovePayload(form) {
  const reason = str(form.reason).trim();
  const payload =
    form.kind === 'leave'
      ? { start: form.start, end: form.end, reason }
      : form.kind === 'expense'
        ? { category: str(form.category).trim(), amount: String(Number(form.amount)), reason }
        : { company: str(form.company).trim(), file: str(form.file).trim(), reason };
  return { kind: form.kind, payload };
}

/* ───────── 工作汇报 ───────── */

export const blankReport = (today) => ({ date: today, items: ['', ''], extra: '' });

export function validateReport(form) {
  const items = asArray(form.items).map((s) => str(s).trim()).filter(Boolean);
  if (!items.length) return { ok: false, error: '请至少写一条' };
  return { ok: true, error: '' };
}

export const toReportPayload = (form) => ({
  date: form.date,
  items: asArray(form.items).map((s) => str(s).trim()).filter(Boolean),
  extra: str(form.extra).trim(),
});

export const normalizeReportFiles = (raw) => objList(asObj(raw).files).map((f) => ({ name: str(f.name), mtime: str(f.mtime) }));

/* ───────── 新手入门 ───────── */

export function normalizeOnboarding(raw) {
  const j = asObj(raw);
  const steps = objList(j.steps).map((s) => ({
    id: str(s.id),
    title: str(s.title),
    blurb: str(s.blurb),
    doneCount: num(s.done_count),
    taskCount: num(s.task_count),
    complete: !!s.complete,
    tasks: objList(s.tasks).map((t) => ({
      id: str(t.id),
      title: str(t.title),
      desc: str(t.desc),
      done: !!t.done,
      autoDone: !!t.auto_done,
      manualDone: !!t.manual_done,
      taskKey: str(t.task_key),
      goto: asObj(t.goto),
    })),
  }));
  const p = asObj(j.progress);
  return {
    title: str(j.title) || '新手入门',
    thesis: str(j.thesis),
    ironRules: asArray(j.iron_rules).map(str),
    steps,
    currentStep: str(j.current_step) || (steps[0] ? steps[0].id : ''),
    progress: { done: num(p.done), total: num(p.total), pct: num(p.pct) },
    counts: asObj(j.counts),
  };
}

export const ONBOARDING_STATS = [
  ['operators', '操作员'],
  ['products', '商品'],
  ['customers', '客户'],
  ['suppliers', '供应商'],
  ['inventory', '有库存 SKU'],
  ['so_confirmed', '已过账销订'],
  ['outbound_confirmed', '已过账出库'],
  ['cash_confirmed', '收付款单'],
];

export const CORE_FLOW_HELP = [
  '1）建档案：员工 / 商品 / 客户 / 供应商',
  '2）录期初：库存与往来摸清（或吸收管家婆）',
  '3）做业务：销售订单 → 仓库出库 → 财务收款；进货订单 → 仓库入库 → 付款',
  '4）看报表：库存 / 销售 / 对账',
  '铁律：销售开单不出库；采购开单不收货；动库存只有仓库。',
];

/**
 * 任务里的 goto → 新版跳转目标：{ kind:'menu', id } / { kind:'help' } / { kind:'absorb' } / null。
 * 旧版 menu / doc 都是菜单项 id；module 是 AI 智管模块（smart_<module>）。
 */
export function resolveGoto(goto) {
  const g = asObj(goto);
  if (g.type === 'menu' && g.id) return { kind: 'menu', id: str(g.id) };
  if (g.type === 'doc' && g.doc_type) return { kind: 'menu', id: str(g.doc_type) };
  if (g.type === 'module' && g.module) return { kind: 'menu', id: `smart_${str(g.module)}` };
  if (g.type === 'action' && g.id === 'absorb') return { kind: 'menu', id: 'absorb_gjp' };
  if (g.type === 'doc_help') return { kind: 'help' };
  return null;
}

/* ───────── AI 助手录单 ───────── */

export const AI_ORDER_TYPES = [
  { value: 'so', label: '销售订单' },
  { value: 'outbound', label: '销售单（出库）' },
  { value: 'po', label: '进货订单' },
];

export function normalizeAiDraft(raw) {
  const j = asObj(raw);
  return {
    docType: str(j.doc_type) || 'so',
    docTypeLabel: str(j.doc_type_label),
    partner: str(j.partner),
    confidence: j.confidence == null ? null : num(j.confidence),
    engine: str(j.engine),
    intentReason: str(j.intent_reason),
    warnings: asArray(j.warnings).map(str),
    lines: objList(j.lines).map((l) => ({ product_name: str(l.product_name || l.name), sku: str(l.sku), qty: l.qty == null ? 0 : num(l.qty), price: l.price == null ? 0 : num(l.price) })),
    source: j,
  };
}

/** 把页面上改过的草稿合回后端给的整份 draft（后端 create 要的是它自己 parse 出来的结构） */
export function toAiCreatePayload(draft) {
  const base = { ...asObj(draft.source) };
  base.doc_type = draft.docType;
  base.doc_type_label = (AI_ORDER_TYPES.find((t) => t.value === draft.docType) || {}).label || draft.docType;
  base.partner = str(draft.partner).trim();
  base.lines = asArray(draft.lines).map((l, i) => ({ ...asObj(asArray(base.lines)[i]), product_name: str(l.product_name).trim(), sku: str(l.sku).trim(), qty: num(l.qty), price: num(l.price) }));
  return { draft: base };
}

export function validateAiDraft(draft) {
  if (!str(draft.partner).trim()) return '请填写往来单位';
  const lines = asArray(draft.lines).filter((l) => str(l.product_name).trim() || str(l.sku).trim());
  if (!lines.length) return '没有可用的商品行';
  if (lines.some((l) => !(num(l.qty) > 0))) return '每行数量必须大于 0';
  return '';
}
