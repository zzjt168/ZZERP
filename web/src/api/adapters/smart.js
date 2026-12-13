// AI 智管 / 信息类「看板」页：纯函数适配层（无依赖，可 node --test）。
// 每块看板 = { fetch: [{ key, url, optional? }], build(data) → { sub, sections, tabs?, search? } }，
// 页面（SmartBoard.vue）只认 sections：light / banner / kpis / list / bullets / notes / pre / table / actions / cards。
// 接口（都是已有的只读接口）：/api/module/{cash,payroll,sales}、/api/advisor、/api/erp/overview、/api/todo/summary、
// /api/erp/biz-report?kind=operators、/api/contacts、/api/erp/ai-center/*、/api/erp/gjp/sync_status。
import { asArray, asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';

const kpi = (items) => ({ type: 'kpis', items: objList(items).map((k) => ({ label: str(k.label), value: str(k.value) || '—' })) });
const notes = (items) => ({ type: 'notes', items: asArray(items).map(str).filter(Boolean) });
const money = (v) => num(v).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const TONES = new Set(['red', 'yellow', 'green']);
const tone = (v) => (TONES.has(str(v)) ? str(v) : '');

/* ───────── 资金风控 ───────── */
function buildCash(d) {
  const j = asObj(d.main);
  const sections = [
    { type: 'light', tone: tone(j.light), title: str(j.light_zh) || '—', sub: `数据日 ${str(j.as_of) || '—'} · 建议发薪日 ${str(j.pay_date) || '—'}` },
    kpi(j.kpis),
  ];
  const companies = objList(j.companies);
  if (companies.length) {
    sections.push({
      type: 'list',
      title: `六公司（截至 ${str(j.as_of) || '—'}）`,
      items: companies.map((c) => ({ title: `${str(c.id)} · ${str(c.full)}`, sub: `现金 ${str(c.cash)} · 承兑 ${str(c.acceptance)}\n应收 ${str(c.receivables)} · 应付 ${str(c.payables)}` })),
    });
  }
  sections.push(notes([...asArray(j.advice), j.hint]));
  return { sub: '六公司资金台账 · 与手机同口径', sections };
}

/* ───────── 人效薪酬 ───────── */
function buildPayroll(d) {
  const j = asObj(d.main);
  const sections = [kpi(j.kpis)];
  const unreported = asArray(j.unreported_names).map(str).filter(Boolean);
  if (unreported.length) sections.push({ type: 'bullets', title: '未汇报', items: [unreported.join('、')] });
  const risk = objList(j.risk_top);
  if (risk.length) {
    sections.push({ type: 'list', title: '需关注', items: risk.map((p) => ({ title: str(p.name), sub: `分 ${p.score == null ? '—' : str(p.score)} · ${str(p.risk)}` })) });
  }
  sections.push(notes([...asArray(j.notes), j.hint]));
  return { sub: `${str(j.period)} · 发薪日 ${str(j.pay_date) || '—'}`, sections };
}

/* ───────── 销售作战 ───────── */
function buildSales(d) {
  const j = asObj(d.main);
  const sections = [];
  if (j.thesis) sections.push({ type: 'banner', text: str(j.thesis) });
  const rec = asObj(j.reconcile);
  if (rec.summary) sections.push({ type: 'light', tone: 'red', title: '营收核对 · 以管家婆为准', sub: `${str(rec.summary)}\n${str(rec.date)} ${str(rec.line)}`.trim() });
  if (j.ali) sections.push(notes([j.ali]));
  objList(j.lines).forEach((l) => sections.push({ type: 'light', tone: tone(l.light), title: `${str(l.name)} · ${str(l.light_zh)}`, sub: `负责人：${str(l.owner) || '—'}\n${str(l.action)}\n${str(l.focus)}`.trim() }));
  const z = asObj(j.zzjt);
  if (z.rfqs || z.orders) {
    sections.push({ type: 'kpis', title: '独立站（缓存）', items: [{ label: '询盘', value: str(z.rfqs) || '—' }, { label: '成单', value: str(z.orders) || '—' }, { label: 'GMV', value: str(z.gmv) || '—' }, { label: '转化', value: str(z.conversion) || '—' }] });
  }
  const top = objList(j.top_gp);
  if (top.length) sections.push({ type: 'list', title: `毛利 Top · ${str(j.sales_period)}`, items: top.map((p, i) => ({ title: `${i + 1}. ${str(p.name)}`, sub: str(p.gp) })) });
  sections.push(notes([j.hint]));
  return { sub: '三线态势 · 与手机销售作战同数据', sections };
}

/* ───────── 经营参谋 ───────── */
function advisorItems(items) {
  return asArray(items).map((it) => (typeof it === 'string' ? it : { level: str(it && it.level), title: str(it && it.title), detail: str(it && it.detail), owner: str(it && it.owner) }));
}

function buildAdvisor(d) {
  const j = asObj(d.main);
  const lights = asObj(j.traffic_lights);
  const cov = asObj(j.report_coverage);
  const sections = [];
  if (j._redacted) sections.push(notes([j._redact_note || '已脱敏']));
  sections.push(kpi([
    { label: '红灯', value: str(num(lights.red)) },
    { label: '黄灯', value: str(num(lights.yellow)) },
    { label: '近14天汇报人数', value: str(num(cov.active_count)) },
    { label: '发薪日', value: str(j.pay_date) || '—' },
  ]));
  sections.push({ type: 'bullets', title: '经营策略', items: advisorItems(j.strategy), empty: '暂无策略建议' });
  sections.push({ type: 'bullets', title: '人员建议', items: advisorItems(j.people), empty: '暂无人员建议' });
  sections.push({ type: 'bullets', title: '薪酬 / 资金建议', items: advisorItems(j.payroll), empty: '暂无薪酬建议（或已脱敏）' });
  sections.push({
    type: 'bullets',
    title: '今日必决',
    items: objList(j.must_decide_today).map((m) => ({ level: str(m.severity), title: str(m.title), detail: `${str(m.reason)} → ${str(m.action)}`, owner: str(m.owner) })),
    empty: '暂无必决项',
  });
  const cb = asObj(j.cursor_brief);
  if (Object.keys(cb).length) {
    sections.push({ type: 'pre', title: 'Cursor 正式简报', meta: `${str(cb.title) || 'Cursor 简报'} · ${str(cb._mtime || cb.mtime || cb.written_at)} · ${str(cb.by) || 'Cursor'}`, text: str(cb.body || cb.summary).slice(0, 4000) });
  } else {
    sections.push(notes(['Cursor 正式简报尚未写入；上面是系统规则引擎的初步判断。投喂数据后对 Cursor 说「更新经营参谋」即可刷新。']));
  }
  const inbox = objList(j.inbox);
  sections.push({ type: 'list', title: '最近投喂', items: inbox.map((f) => ({ title: str(f.name), sub: `${str(f.mtime)} · ${str(f.preview).slice(0, 80)}` })), empty: '还没有投喂' });
  return { sub: 'Cursor 主维护 · ERP + 工作汇报 + 微信投喂 → 给老板与管理层的初步判断', sections, extras: 'advisor' };
}

/* ───────── 司令台 ───────── */
function buildCommand(d) {
  const ov = asObj(d.overview);
  const todo = asObj(d.todo);
  const t = asObj(ov.todos);
  const k = asObj(ov.kpi);
  const pend = num(todo.pending_approve != null ? todo.pending_approve : todo.pending);
  const review = num(t.pending_review || t.draft_today);
  const low = num(t.low_stock || t.notify_me);
  const profit = k.profit != null ? k.profit : ov.profit_amt;
  return {
    sub: '今日必决',
    sections: [
      kpi([
        { label: '待我审批', value: str(pend) },
        { label: '今日草稿待过账', value: str(review) },
        { label: '库存预警', value: str(low) },
        { label: '本月利润', value: money(profit) },
      ]),
      {
        type: 'actions',
        items: [
          { label: '去待办', to: 'smart_todo', primary: true },
          { label: '经营参谋', to: 'smart_advisor' },
          { label: '库存预警', to: 'stock_warning' },
          { label: '业务草稿', to: 'drafts' },
          { label: '滞销/未销售分析', to: 'slow_moving' },
          { label: '经营概况', to: 'overview' },
        ],
      },
      {
        type: 'bullets',
        title: '今日必决建议',
        items: [
          pend > 0 ? `有 ${pend} 条审批等你拍板` : '审批队列清空',
          review > 0 ? `有 ${review} 张今日草稿待过账` : '今日草稿已清',
          low > 0 ? `库存预警 ${low} 条，建议补货` : '库存预警正常',
        ],
      },
    ],
  };
}

/* ───────── 组织人才 ───────── */
function buildOrg(d) {
  const rows = objList(asObj(d.ops).rows).map((r) => ({ name: str(r.name), dept: str(r.dept), roles: str(r.roles || r.role) }));
  const sections = asArray(asObj(d.contacts).sections);
  const book = [];
  sections.forEach((sec) => {
    const s = asObj(sec);
    book.push({ type: 'list', tab: 'book', title: str(s.dept), items: objList(s.people).map((p) => ({ title: str(p.name), sub: `${asArray(p.roles).map(str).join('、')}${p.note ? ` · ${str(p.note)}` : ''}`, search: `${str(p.name)} ${asArray(p.roles).join(' ')} ${str(p.note)} ${str(s.dept)}` })) });
  });
  return {
    sub: '操作员花名册 · 通讯录',
    tabs: [{ id: 'ops', label: '操作员花名册' }, { id: 'book', label: '通讯录' }],
    search: '搜姓名 / 部门 / 岗位',
    sections: [
      { type: 'table', tab: 'ops', columns: [{ prop: 'name', label: '姓名' }, { prop: 'dept', label: '部门' }, { prop: 'roles', label: '岗位' }], rows: rows.map((r) => ({ ...r, search: `${r.name} ${r.dept} ${r.roles}` })), empty: '暂无' },
      ...book,
    ],
  };
}

/* ───────── 消息（待关注汇总，点进对应页面） ───────── */
function buildMsg(d) {
  const t = asObj(asObj(d.overview).todos);
  const alert = asObj(asObj(d.sync).sync_alert);
  const syncFail = Object.keys(alert).length > 0 && alert.ok === false;
  const draft = num(t.pending_review != null ? t.pending_review : t.draft);
  const low = num(t.notify_me != null ? t.notify_me : t.low_stock);
  const open = num(t.open_orders);
  const overdue = num(t.overdue_partners);
  const today = num(t.today_outbound_cnt);
  const cards = [];
  if (syncFail) cards.push({ title: str(alert.title) || '复制同步失败', desc: str(alert.message || alert.action).slice(0, 80) || '请检查管家婆同步', n: 1, tone: 'rose', to: 'gjp_sync_passthru' });
  cards.push(
    { title: '库存预警', desc: '低于安全库存的商品', n: low, tone: 'amber', to: 'stock_warning' },
    { title: '待过账草稿', desc: '未审核 / 未过账单据', n: draft, tone: 'blue', to: 'drafts' },
    { title: '未完成订单', desc: '部分调用或已过账未完结', n: open, tone: 'cyan', to: 'r_open_orders' },
    { title: '超期应收', desc: '客户账龄超期户数', n: overdue, tone: 'rose', to: 'overdue_arap' },
    { title: '今日已出库销售', desc: '今日已过账销售单笔数', n: today, tone: 'green', to: 'outbound' },
  );
  const total = draft + low + open + overdue + (syncFail ? 1 : 0);
  return { sub: `共 ${total} 条待关注（预警 / 待审 / 订单 / 超期${syncFail ? ' / 同步' : ''}）`, sections: [{ type: 'cards', items: cards }] };
}

/* ───────── 单据同步穿透 ───────── */
const SYNC_DOC_MENU = {
  po: 'po', inbound: 'inbound', so: 'so', outbound: 'outbound', sales_return: 'sales_return', purchase_return: 'purchase_return',
  receipt: 'receipt', payment: 'payment', other_expense: 'other_expense', other_in: 'other_in', other_out: 'other_out',
  stock_transfer: 'stock_transfer', stock_adjust: 'stock_adjust', stock_check: 'stock_check',
};

function buildSync(d) {
  const j = asObj(d.main);
  const sum = asObj(j.summary);
  const session = asObj(j.session);
  const sections = [];
  const alert = asObj(j.sync_alert);
  if (Object.keys(alert).length && alert.ok === false) sections.push({ type: 'light', tone: 'red', title: str(alert.title) || '复制同步失败', sub: str(alert.message || alert.action) });
  sections.push(kpi([
    { label: '单据总数', value: str(num(sum.total_bills)) },
    { label: '有明细', value: str(num(sum.with_lines)) },
    { label: '明细覆盖率', value: `${num(sum.cover_pct)}%` },
    { label: '最近同步', value: str(sum.latest_sync) || '—' },
  ]));
  sections.push({
    type: 'table',
    title: '各类单据明细覆盖（点单据类型进对应列表）',
    columns: [
      { prop: 'label', label: '单据类型', link: true },
      { prop: 'total', label: '单据数', align: 'right' },
      { prop: 'with_lines', label: '有明细', align: 'right' },
      { prop: 'empty', label: '缺明细', align: 'right' },
      { prop: 'cover', label: '覆盖率', align: 'right' },
      { prop: 'last_sync', label: '最近同步' },
    ],
    rows: objList(j.coverage).map((c) => ({
      label: str(c.label),
      total: num(c.total),
      with_lines: num(c.with_lines),
      empty: num(c.empty),
      cover: `${num(c.cover_pct)}%`,
      last_sync: str(c.last_sync) || '—',
      to: SYNC_DOC_MENU[str(c.kind)] || '',
      warn: num(c.empty) > 0,
    })),
    empty: '暂无同步记录',
  });
  const recent = objList(j.recent);
  if (recent.length) sections.push({ type: 'list', title: '最近同步', items: recent.map((r) => ({ title: str(r.title || r.doc_no || r.kind), sub: str(r.at || r.time || r.message) })) });
  sections.push(notes([
    session.ok ? '管家婆登录态正常' : '管家婆登录态未连接（只影响「立即同步」，不影响泽众本地数据）',
    j.writes_source_erp === false ? '本页只读泽众本地的同步状态，不会写管家婆。' : '',
  ]));
  return { sub: '泽众本地 ← 管家婆 复制同步覆盖情况（只读）', sections, extras: 'absorb' };
}

/* ───────── AI 组织中枢 ───────── */
export const AIC_TABS = [
  { id: 'board', label: '看板' },
  { id: 'replace', label: '替代进度' },
  { id: 'factory', label: '工厂健康' },
  { id: 'wartime', label: 'AI生产线' },
  { id: 'roi', label: '省时账本' },
  { id: 'group', label: '集团经营' },
  { id: 'brain', label: 'Brain' },
  { id: 'context', label: 'Context' },
];

export function buildAiCenter(d, tabId = 'board') {
  const j = asObj(d.main);
  const text = tabId === 'board' ? str(j.markdown) || '（暂无内容）' : JSON.stringify(j, null, 2);
  return { sub: '只读 · 看板与运行状态', tabs: AIC_TABS, sections: [{ type: 'pre', title: (AIC_TABS.find((t) => t.id === tabId) || {}).label || tabId, meta: str(j.path), text }] };
}

/* ───────── 看板注册表 ───────── */
export const SMART_BOARDS = {
  smart_cash: { menuId: 'smart_cash', path: '/smart/cash', routeName: 'SmartCash', title: '资金风控', fetch: [{ key: 'main', url: '/api/module/cash' }], build: buildCash },
  smart_payroll: { menuId: 'smart_payroll', path: '/smart/payroll', routeName: 'SmartPayroll', title: '人效薪酬', fetch: [{ key: 'main', url: '/api/module/payroll' }], build: buildPayroll },
  smart_sales: { menuId: 'smart_sales', path: '/smart/sales', routeName: 'SmartSales', title: '销售作战', fetch: [{ key: 'main', url: '/api/module/sales' }], build: buildSales },
  smart_advisor: { menuId: 'smart_advisor', path: '/smart/advisor', routeName: 'SmartAdvisor', title: '经营参谋', fetch: [{ key: 'main', url: '/api/advisor' }], build: buildAdvisor },
  smart_command: {
    menuId: 'smart_command',
    path: '/smart/command',
    routeName: 'SmartCommand',
    title: '司令台',
    fetch: [
      { key: 'overview', url: '/api/erp/overview?period=month&lite=1', optional: true },
      { key: 'todo', url: '/api/todo/summary', optional: true },
    ],
    build: buildCommand,
  },
  smart_org: {
    menuId: 'smart_org',
    path: '/smart/org',
    routeName: 'SmartOrg',
    title: '组织人才',
    fetch: [
      { key: 'ops', url: '/api/erp/biz-report?kind=operators', optional: true },
      { key: 'contacts', url: '/api/contacts', optional: true },
    ],
    build: buildOrg,
  },
  smart_msg: {
    menuId: 'smart_msg',
    path: '/smart/msg',
    routeName: 'SmartMsg',
    title: '消息',
    fetch: [
      { key: 'overview', url: '/api/erp/overview?period=month&lite=1', optional: true },
      { key: 'sync', url: '/api/erp/gjp/sync_status', optional: true },
    ],
    build: buildMsg,
  },
  gjp_sync_passthru: { menuId: 'gjp_sync_passthru', path: '/info/sync', routeName: 'GjpSync', title: '单据同步穿透', fetch: [{ key: 'main', url: '/api/erp/gjp/sync_status' }], build: buildSync },
  smart_ai_center: {
    menuId: 'smart_ai_center',
    path: '/smart/ai-center',
    routeName: 'SmartAiCenter',
    title: 'AI组织中枢',
    fetch: (tab) => [{ key: 'main', url: `/api/erp/ai-center/${tab || 'board'}` }],
    tabbed: true,
    build: (d, tab) => buildAiCenter(d, tab),
  },
};

export const smartBoard = (k) => SMART_BOARDS[k];

/** 看板里搜索框的前端过滤：只过滤带 search 字段的 table 行 / list 项；空关键字原样返回 */
export function filterSections(sections, q, tab = '') {
  const kw = str(q).trim().toLowerCase();
  return asArray(sections)
    .filter((s) => !s.tab || s.tab === tab)
    .map((s) => {
      if (!kw) return s;
      if (s.type === 'table') return { ...s, rows: s.rows.filter((r) => !r.search || r.search.toLowerCase().includes(kw)) };
      if (s.type === 'list') return { ...s, items: s.items.filter((i) => !i.search || i.search.toLowerCase().includes(kw)) };
      return s;
    })
    .filter((s) => !(kw && s.type === 'list' && s.tab && !s.items.length));
}
